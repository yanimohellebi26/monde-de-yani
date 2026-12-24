import { alea } from 'seedrandom'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { cos, float, Fn, instance, instancedBufferAttribute, mix, normalLocal, normalWorld, positionLocal, positionView, rotateUV, screenSize, screenUV, sin, smoothstep, step, texture, uniform, uv, vec2, vec3 } from 'three/tsl'
import * as THREE from 'three/webgpu'
import { Game } from '../Game.js'
import { MeshDefaultMaterial } from '../Materials/MeshDefaultMaterial.js'
import { Proches } from '../../yani/Proches.js'

const rng = new alea('foliage')

export class Foliage
{
    constructor(references, colorANode, colorBNode, seeThrough = false)
    {
        this.game = Game.getInstance()

        this.references = references
        this.colorANode = colorANode
        this.colorBNode = colorBNode
        this.seeThrough = seeThrough
        this.seeThroughMultiplier = 1

        this.setGeometry()
        this.setMaterial()
        this.setFromReferences()
        this.setInstancedMesh()

        this.game.ticker.events.on('tick', () =>
        {
            this.update()
        }, 10)
    }

    setGeometry()
    {
        const count = 80
        const planes = []

        for(let i = 0; i < count; i++)
        {
            const plane = new THREE.PlaneGeometry(0.8, 0.8)

            // Position
            const spherical = new THREE.Spherical(
                1 - Math.pow(rng(), 3),
                Math.PI * 2 * rng(),
                Math.PI * rng()
            )
            const position = new THREE.Vector3().setFromSpherical(spherical)

            plane.rotateZ(rng() * 9999)
            plane.rotateY(0)
            plane.translate(
                position.x,
                position.y,
                position.z
            )

            // Normal
            const normal = position.clone().normalize()
            const normalArray = new Float32Array(12)
            for(let i = 0; i < 4; i++)
            {
                const i3 = i * 3

                const position = new THREE.Vector3(
                    plane.attributes.position.array[i3    ],
                    plane.attributes.position.array[i3 + 1],
                    plane.attributes.position.array[i3 + 2],
                )

                const mixedNormal = position.lerp(normal, 0.85)
                
                normalArray[i3    ] = mixedNormal.x
                normalArray[i3 + 1] = mixedNormal.y
                normalArray[i3 + 2] = mixedNormal.z
            }
            
            plane.setAttribute('normal', new THREE.BufferAttribute(normalArray, 3))

            // Save
            planes.push(plane)
        }

        // Merge all planes
        this.geometry = mergeGeometries(planes)
    }

    setMaterial()
    {
        this.material = {}
        
        // Alpha
        this.material.threshold = uniform(0.3)

        this.material.seeThroughPosition = uniform(vec2())
        this.material.seeThroughEdgeMin = uniform(0.11)
        this.material.seeThroughEdgeMax = uniform(0.57)
        this.material.seeThroughDepth = uniform(1000)

        const foliageAlpha = Fn(() =>
        {
            const rotatedUv = rotateUV(
                uv(),
                this.game.wind.offsetNode(positionLocal.xz).length().mul(2.2),
                vec2(0.5)
            )
            
            return texture(this.game.resources.foliageTexture, rotatedUv).r
        })

        const alphaNode = Fn(() =>
        {
            let alpha = float(1)

            // See through around the vehicle
            if(this.seeThrough)
            {
                // Distance to vehicle fade
                const toVehicle = screenUV.sub(this.material.seeThroughPosition)
                toVehicle.mulAssign(vec2(screenSize.x.div(screenSize.y), 1))
                const distanceToVehicle = toVehicle.length()
                const distanceFade = smoothstep(this.material.seeThroughEdgeMin, this.material.seeThroughEdgeMax, distanceToVehicle).toVar()

                // Yani : seules les feuilles entre la caméra et la voiture s'effacent ; celles de derrière restent pleines
                const devant = step(positionView.z.negate(), this.material.seeThroughDepth)
                distanceFade.assign(mix(float(1), distanceFade, devant))

                // Foliage texture
                const foliageSDF = foliageAlpha()

                // Alpha
                alpha.assign(foliageSDF.mul(distanceFade.mul(this.material.threshold.oneMinus()).add(this.material.threshold)))
            }
            else
            {
                // Alpha
                alpha.assign(foliageAlpha())
            }

            alpha.subAssign(this.material.threshold)
            return alpha
        })()
        
        // Instance
        const colorNode = Fn(() =>
        {
            const mixStrength = normalWorld.dot(this.game.lighting.directionUniform).smoothstep(0, 1)
            return mix(this.colorANode, this.colorBNode, mixStrength)
        })()
        this.material.instance = new MeshDefaultMaterial({
            // shadowSide: THREE.FrontSide,
            colorNode: colorNode,
            alphaNode: alphaNode,
            hasWater: false
        })
        // this.material.instance.outputNode = vec4(colorNode, 1)
    
        // Position
        // Yani : les plans sont tournés vers la caméra dans le shader. Chaque feuillage garde son
        // angle propre (attribut d'instance), puis la base « face à la caméra », commune à tous, est
        // un uniforme mis à jour à chaque image : plus de matrices recalculées ni renvoyées au GPU.
        this.material.face = uniform(new THREE.Matrix3())
        this.material.instance.positionNode = Fn( ( { object } ) =>
        {
            const angle = instancedBufferAttribute(this.anglesAttribute)
            const c = cos(angle)
            const s = sin(angle)
            const tourner = (v) => this.material.face.mul(vec3(v.x.mul(c).sub(v.y.mul(s)), v.x.mul(s).add(v.y.mul(c)), v.z))
            positionLocal.assign(tourner(positionLocal))
            normalLocal.assign(tourner(normalLocal))

            instance(this.instanceMatrix).toStack()

            return positionLocal//.add(vec3(wind.x, 0, wind.y).mul(multiplier))
        })()

        // Received shadow position
        this.material.shadowOffset = uniform(1)
        this.material.instance.receivedShadowPositionNode = positionLocal.add(this.game.lighting.directionUniform.mul(this.material.shadowOffset))

        this.material.instance.maskShadowNode = texture(this.game.resources.foliageTexture).r.greaterThan(0.5)
    }

    setFromReferences()
    {
        // Yani : matrices fixes (position et taille) ; l'orientation se fait dans le shader
        this.transformMatrices = []
        const angles = new Float32Array(this.references.length)

        let i = 0
        for(const _child of this.references)
        {
            const object = new THREE.Object3D()
            object.position.copy(_child.position)
            object.scale.setScalar(_child.scale.x)
            object.updateMatrix()

            this.transformMatrices.push(object.matrix)
            angles[i++] = Math.PI * 2 * rng()
        }
        this.anglesAttribute = new THREE.InstancedBufferAttribute(angles, 1)

        this.directionFace = new THREE.Vector3()
        this.axeX = new THREE.Vector3()
        this.axeY = new THREE.Vector3()
        this.baseFace = new THREE.Matrix4()
        this.orienter(this.game.view.spherical.offset)
    }

    /** base commune « face à la caméra » (comme Object3D.lookAt, axe Z vers la caméra) */
    orienter(versCamera)
    {
        if(versCamera.lengthSq() === 0)
            return
        const z = this.directionFace.copy(versCamera).normalize()
        const x = this.axeX.set(0, 1, 0).cross(z)
        if(x.lengthSq() < 1e-8)
            return
        x.normalize()
        const y = this.axeY.copy(z).cross(x)
        this.baseFace.makeBasis(x, y, z)
        this.material.face.value.setFromMatrix4(this.baseFace)
    }
    
    setInstancedMesh()
    {
        this.mesh = new THREE.InstancedMesh(this.geometry, this.material.instance, this.transformMatrices.length)
        this.mesh.receiveShadow = true
        this.mesh.castShadow = true
        this.mesh.count = this.transformMatrices.length
        this.mesh.frustumCulled = false
        this.game.scene.add(this.mesh)

        this.instanceMatrix = new THREE.InstancedBufferAttribute(new Float32Array(this.mesh.count * 16), 16)

        let i = 0
        for(const matrix of this.transformMatrices)
        {
            matrix.toArray(this.instanceMatrix.array, i * 16)
            i++
        }

        // Yani : seuls les feuillages visibles sont envoyés au GPU
        Proches.ajouter(this.mesh, this.instanceMatrix, [ this.anglesAttribute ])
    }

    update()
    {
        this.orienter(this.game.view.spherical.offset)

        this.material.seeThroughPosition.value.copy(this.game.world.visualVehicle.screenPosition)

        // Yani : le trou ne vise que les feuilles devant la voiture (seeThroughDepth), il peut donc rester large
        // sans faire paraître morts les arbres d'à côté
        this.material.seeThroughDepth.value = this.game.world.visualVehicle.profondeurVue - 0.8
        this.material.seeThroughEdgeMin.value = 3 / this.game.view.spherical.radius.current * this.seeThroughMultiplier
        this.material.seeThroughEdgeMax.value = 10 / this.game.view.spherical.radius.current * this.seeThroughMultiplier
    }
}