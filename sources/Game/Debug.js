import * as THREE from 'three/webgpu'

export class Debug
{
    /**
     * Yani : Tweakpane et ses greffons (environ 450 Ko) ne sont chargés qu'avec #debug dans
     * l'adresse. Game.init() attend ce chargement avant de créer le Debug.
     */
    static async preparer()
    {
        if(!location.hash.match(/debug/i))
            return
        const [ tweakpane, essentials, camerakit, stats ] = await Promise.all([
            import('tweakpane'),
            import('@tweakpane/plugin-essentials'),
            import('@tweakpane/plugin-camerakit'),
            import('stats-gl'),
        ])
        Debug.modules = { Pane: tweakpane.Pane, EssentialsPlugin: essentials, CamerakitPlugin: camerakit, Stats: stats.default }
    }

    constructor()
    {
        
        this.active = location.hash.match(/debug/i) && Debug.modules

        if(this.active)
        {
            const { Pane, EssentialsPlugin, CamerakitPlugin } = Debug.modules
            this.panel = new Pane()
            this.panel.registerPlugin(EssentialsPlugin)
            this.panel.registerPlugin(CamerakitPlugin)

            addEventListener('keydown', (event) =>
            {
                if(event.code === 'KeyH')
                    this.panel.hidden = !this.panel.hidden
            })
        }
    }

    addManualBinding(panel, object, property, settings, update, manual = false)
    {
        const binding = {}
        binding.manual = manual
        binding.manualValue = object[property]
        binding.update = () =>
        {
            object[property] = binding.manual ? binding.manualValue : update()
        }

        if(this.active)
        {
            binding.instance = panel.addBinding(binding, 'manualValue', settings)
            binding.instance.on('change', () => { binding.manual = true })
            
            this.addButtons(
                panel,
                {
                    manual: () =>
                    {
                        binding.manual = true
                        binding.manualValue = object[property]
                        binding.instance.refresh()
                    },
                    auto: () =>
                    {
                        binding.manual = false
                        binding.update()
                        binding.manualValue = object[property]
                    }
                },
                ''
            )
        }

        return binding
    }

    addThreeColorBinding(panel, object, label)
    {
        return panel.addBinding({ color: object.getHex(THREE.SRGBColorSpace) }, 'color', { label: label, view: 'color' })
                    .on('change', tweak => { object.set(tweak.value) })
    }

    addButtons(panel, buttons, title = '')
    {
        const buttonKeys = Object.keys(buttons)

        panel
            .addBlade({
                view: 'buttongrid',
                size: [ buttonKeys.length, 1 ],
                cells: (x, y) => ({
                    title: [
                        buttonKeys,
                    ][y][x],
                }),
                label: title,
            })
            .on('click', (event) =>
            {
                buttons[event.cell.title](event.cell.title)
            })
    }
}