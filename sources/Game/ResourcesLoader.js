import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js'
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js'
import * as THREE from 'three/webgpu'
import { Game } from './Game.js'

export class ResourcesLoader
{
    constructor()
    {
        this.game = Game.getInstance()
        this.loaders = new Map()
        this.cache = new Map()
    }

    getLoader(_type)
    {
        if(this.loaders.has(_type))
            return this.loaders.get(_type)

        let loader = null
        
        if(_type === 'texture')
        {
            loader = new THREE.TextureLoader()
        }
        // Yani : sans VITE_COMPRESSED (aucun modèle ni texture KTX2 dans l'île), Vite retire cette
        // branche et le KTX2Loader avec son décodeur ne sont plus dans le bundle
        else if(_type === 'textureKtx' && import.meta.env.VITE_COMPRESSED)
        {
            loader = new KTX2Loader()
            loader.setTranscoderPath('./basis/')
            loader.detectSupport(this.game.rendering.renderer)
        }
        else if(_type === 'draco')
        {
            loader = new DRACOLoader()
            loader.setDecoderPath('./draco/')
            loader.preload()
        }
        else if(_type === 'gltf')
        {
            const dracoLoader = this.getLoader('draco')

            loader = new GLTFLoader()
            loader.setDRACOLoader(dracoLoader)
            if(import.meta.env.VITE_COMPRESSED)
                loader.setKTX2Loader(this.getLoader('textureKtx'))
        }

        this.loaders.set(_type, loader)

        return loader
    }

    load(_files, _progressCallback = null)
    {
        return new Promise((resolve, reject) =>
        {
            let toLoad = _files.length
            const loadedResources = {}

            // Progress
            const progress = () =>
            {
                toLoad--

                if(typeof _progressCallback === 'function')
                    _progressCallback(toLoad, _files.length)
                
                if(toLoad === 0)
                    resolve(loadedResources)
            }

            // Save
            const save = (_file, _resource) =>
            {
                // Apply modifier
                if(typeof _file[3] !== 'undefined')
                    _file[3](_resource)
                    
                // Save in resources object
                loadedResources[_file[0]] = _resource

                // Save in cache
                this.cache.set(_file[1], _resource)
            }

            // Error : un fichier qui échoue est redemandé (coupure réseau, erreur passagère du serveur)
            // avant d'abandonner, et l'erreur dit quel fichier et pourquoi
            const ESSAIS = 3
            const DELAIS = [ 600, 2000 ]
            let echoue = false
            const error = (_file, _erreur, _essai) =>
            {
                if(echoue)
                    return

                if(_essai < ESSAIS)
                {
                    console.warn(`Chargement > ${_file[1]} : essai ${_essai} sur ${ESSAIS} raté, nouvel essai`, _erreur)
                    setTimeout(() => charger(_file, _essai + 1), DELAIS[_essai - 1] ?? 2000)
                    return
                }

                echoue = true
                const cause = _erreur?.message ?? _erreur?.target?.status ?? _erreur?.type ?? String(_erreur)
                const erreur = new Error(`Chargement > ${_file[1]} impossible à charger après ${ESSAIS} essais (${cause})`)
                erreur.fichier = _file[1]
                erreur.cause = _erreur
                console.error(erreur.message, _erreur)
                reject(erreur)
            }

            const charger = (_file, _essai = 1) =>
            {
                const loader = this.getLoader(_file[2])
                loader.load(
                    _file[1],
                    resource => {
                        save(_file, resource)
                        progress()
                    },
                    undefined,
                    (_erreur) => error(_file, _erreur, _essai)
                )
            }

            // Each file
            for(const _file of _files)
            {
                // In cache
                if(this.cache.has(_file[1]))
                {
                    // Save cached file directly in resources object
                    loadedResources[_file[0]] = this.cache.get(_file[1])

                    progress()
                }

                // Not in cache
                else
                {
                    charger(_file)
                }
            }
        })
    }
}