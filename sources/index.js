import './threejs-override.js'
import { Game } from './Game/Game.js'
import { traduirePage } from './yani/langue.js'
import consoleLog from './data/consoleLog.js'

if(import.meta.env.VITE_LOG === '1')
    console.log(
        ...consoleLog
    )

traduirePage()

if(import.meta.env.VITE_GAME_PUBLIC)
    window.game = new Game()
else
    new Game()