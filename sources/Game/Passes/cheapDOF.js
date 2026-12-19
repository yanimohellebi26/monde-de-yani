import { hashBlur } from 'three/examples/jsm/tsl/display/hashBlur.js'
import { convertToTexture, Fn, If, mix, nodeObject, uniform, uv, vec4 } from 'three/tsl'
import { Node } from 'three/webgpu'

class CheapDOFNode extends Node
{
	static get type()
	{
		return 'CheapDOFNode'
	}

	constructor(textureNode)
	{
		super('vec4')

		this.textureNode = textureNode
		this.size = uniform(2)
		this.separation = uniform(1.25)
		this.start = uniform(0.2)
		this.end = uniform(0.5)

		// Yani : 16 échantillons au lieu de 25 (le flou ne touche que le haut et le bas de l'écran)
		this.repeats = uniform(16)
		this.amount = uniform(0.003)
	}

	setup()
	{
		const outputNode = Fn( () =>
		{
			// Strength
			const strength = uv().y.sub(0.5).abs().smoothstep(this.start, this.end)
			// return vec4(vec3(strength), 1)

			// Yani : la bande du milieu n'est pas floutée, inutile d'y faire les échantillons
			const couleur = vec4(this.textureNode).toVar()
			If(strength.greaterThan(0.001), () =>
			{
				const blurOutput = hashBlur(this.textureNode, strength.mul(this.amount), {
					repeats: this.repeats,
					premultipliedAlpha: true
				})
				couleur.assign(mix(couleur, blurOutput, strength))
			})
			return couleur
		} )()

		return outputNode
	}
}

export default CheapDOFNode

/**
 * Yani : l'image passée au flou est opaque et sans valeur négative. Le flou divise par l'alpha moyen de
 * ses 16 échantillons (premultipliedAlpha) : un pixel d'alpha nul ou négatif (eau, feuilles et pétales
 * flottants) faisait exploser la division, et le motif en rayons du flou en tirait une étoile noire sur
 * l'eau, en haut et en bas de l'écran (audit, bug 14). min/max rendent aussi 0 pour un NaN sur ces cartes.
 */
const propre = (node) => Fn(() =>
{
	const c = vec4(node)
	return vec4(c.rgb.max(0).min(16), 1)
})()

export const cheapDOF = (node) => nodeObject(new CheapDOFNode(convertToTexture(propre(node))))