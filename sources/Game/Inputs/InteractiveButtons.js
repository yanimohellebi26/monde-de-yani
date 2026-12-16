import { Events } from '../Events.js'

export class InteractiveButtons
{
    constructor()
    {
        this.events = new Events()
        this.active = false
        this.element = document.querySelector('.js-touch-buttons')
        this.overlay = this.element.querySelector('.js-overlay')
        this.list = new Set()

        this.setItems()
    }

    setItems()
    {
        this.items = new Map()
        const buttons = this.element.querySelectorAll('.js-button')

        for(const button of buttons)
        {
            const item = {
                name: button.dataset.name,
                visible: false,
                element: button
            }
            
            this.items.set(item.name, item)

            const declencher = () =>
            {
                this.events.trigger('click', [ item.name ])
                this.events.trigger(item.name)
            }
            item.element.addEventListener('click', declencher)

            // Yani : au doigt, on réagit au relâchement sans attendre le clic simulé du navigateur
            // (qui n'arrive pas quand un autre doigt tient le joystick)
            let touche = null
            item.element.addEventListener('touchstart', (event) =>
            {
                event.preventDefault()
                event.stopPropagation()
                touche = event.changedTouches[0]?.identifier ?? null
                item.element.classList.add('appui')
            }, { passive: false })
            item.element.addEventListener('touchend', (event) =>
            {
                event.preventDefault()
                event.stopPropagation()
                item.element.classList.remove('appui')
                const fin = [ ...event.changedTouches ].find((t) => t.identifier === touche)
                touche = null
                if(!fin)
                    return
                // relâché hors du bouton : on annule
                const r = item.element.getBoundingClientRect()
                if(fin.clientX >= r.left - 12 && fin.clientX <= r.right + 12 && fin.clientY >= r.top - 12 && fin.clientY <= r.bottom + 12)
                    declencher()
            }, { passive: false })
            item.element.addEventListener('touchcancel', () =>
            {
                touche = null
                item.element.classList.remove('appui')
            })
        }
    }

    updateItems()
    {
        let visibleCount = 0

        this.items.forEach((item) =>
        {
            if(this.list.has(item.name))
            {
                if(!item.visible)
                {
                    item.visible = true 
                    item.element.classList.add('is-visible')
                }

                visibleCount++
            }
            else
            {
                if(item.visible)
                {
                    item.visible = false 
                    item.element.classList.remove('is-visible')
                }
            }
        })

        if(visibleCount)
        {
            this.overlay.classList.add('is-visible')
        }
        else
        {
            this.overlay.classList.remove('is-visible')
        }
    }

    addItems(list = [])
    {
        for(const itemName of list)
            this.list.add(itemName)

        this.updateItems()
    }

    removeItems(list = [])
    {
        for(const itemName of list)
            this.list.delete(itemName)

        this.updateItems()
    }

    clearItems()
    {
        this.list.clear()

        this.updateItems()
    }

    activate()
    {
        if(this.active)
            return

        this.active = true
        this.element.classList.add('is-active')
    }

    deactivate()
    {
        if(!this.active)
            return

        this.active = false
        this.element.classList.remove('is-active')
    }
}