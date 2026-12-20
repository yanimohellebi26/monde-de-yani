// Succès du monde de Yani (sprint 5 : « cataclysm » retiré, la tornade n'est jamais lancée hors débogage) : [ clé, titre, description, total, unique ]
// Les clés gardées du moteur (honk, flips, météo…) sont déclenchées par son code ;
// les nôtres (areas, contenu, pieton, patins, nage, tourDePiste, tourDeCircuit, strike, phare) par sources/yani.

import { anglais } from '../yani/langue.js'
import placements from '../yani/placements.json'

const donnees =
[
    [
        'pieton',
        'Pied à terre',
        'Sors de la voiture (touche <strong>F</strong>).',
        1
    ],
    [
        'areas',
        'Le tour du propriétaire',
        'Entre dans les <strong>dix</strong> bâtiments, labo IA du phare compris.',
        10,
        true
    ],
    [
        'contenu',
        'Curieux',
        'Ouvre <strong>dix</strong> présentoirs différents dans les bâtiments.',
        10,
        true
    ],
    [
        'patins',
        'Huit roues',
        'Chausse les patins (touche <strong>P</strong>).',
        1
    ],
    [
        'nage',
        'Longueur de bassin',
        'Nage dans la piscine ou dans la mer.',
        1
    ],
    [
        'tourDePiste',
        'Tour de piste',
        'Fais un tour complet de la piste d\'athlétisme.',
        1
    ],
    [
        'peche',
        'Pêcheur de projets',
        'Pêche <strong>cinq</strong> projets différents au bout du ponton.',
        5,
        true
    ],
    [
        'strike',
        'Strike',
        'Renverse les dix quilles du bowling d\'un seul coup.',
        1
    ],
    [
        'tourDeCircuit',
        'Pilote',
        'Boucle un tour du circuit en voiture, toutes balises passées.',
        1
    ],
    [
        'carFoot',
        'Lucarne',
        'Marque <strong>trois</strong> buts au Car-Foot, sur l\'îlot des sports.',
        3
    ],
    [
        'arretStand',
        'Arrêt éclair',
        'Fais un arrêt au stand du circuit en moins de <strong>3 s</strong>.',
        1
    ],
    [
        'sea',
        'Plongée',
        'Va voir les poissons, en voiture.',
        1
    ],
    [
        'upsideDown',
        'Tortue',
        'Retrouve-toi sur le toit.',
        1
    ],
    [
        'frontFlip',
        'Salto avant',
        'Fais un salto avant et retombe sur tes quatre roues.',
        1
    ],
    [
        'backFlip',
        'Salto arrière',
        'Fais un salto arrière et retombe sur tes quatre roues.',
        1
    ],
    [
        'suspensions',
        'Suspensions',
        'Fais sauter la voiture <strong>4</strong> fois.',
        4
    ],
    [
        'honk',
        'Pouet',
        'Klaxonne <strong>10</strong> fois.',
        10
    ],
    [
        'explosiveCrates',
        'Démolition',
        'Fais sauter toutes les caisses explosives.',
        // autant que de caisses posées sur l'île (28 aujourd'hui ; le 16 du moteur d'origine tombait trop tôt)
        placements.crates?.length ?? 16,
        true
    ],
    [
        // le point le plus haut qu'on atteint est le sommet du belvédère (7 m, sprint 4 reliefs)
        'goHigh',
        'Altitude',
        'Monte à <strong>7 mètres</strong>, au sommet du belvédère.',
        7
    ],
    [
        // sprint 6 : le passeport plein ouvre la porte du phare (sources/yani/Passeport.js, Phare.js)
        'phare',
        'Gardien du phare',
        'Remplis le passeport de Lyon (<strong>dix</strong> tampons) et monte en haut du phare.',
        1
    ],
    [
        'fullDay',
        'Une journée entière',
        'Reste ici le temps d\'un jour complet.',
        1
    ],
    [
        'distanceDriven',
        'Premier kilomètre',
        'Roule <strong>1 km</strong>.',
        1
    ],
    [
        'distanceDriven',
        'Tour de l\'île',
        'Roule <strong>10 km</strong>.',
        10
    ],
    [
        'weatherRain',
        'Sous la pluie',
        'Assiste à une averse.',
        1
    ],
    [
        'weatherSnow',
        'Neige',
        'Assiste à une chute de neige.',
        1
    ],
    [
        'lightning',
        'Foudroyé',
        'Prends un éclair.',
        1
    ],
    [
        'reset',
        'Rangement',
        'Remets tout à sa place.',
        1
    ],
    [
        'konami',
        'Haut haut bas bas…',
        'Tu connais la suite.',
        1
    ],
    [
        'debug',
        'Sous le capot',
        'Ouvre le panneau de débogage.',
        1
    ],
]

// en anglais : mêmes clés, dans le même ordre
const EN =
[
    [ 'pieton', 'Feet on the ground', 'Get out of the car (<strong>F</strong> key).' ],
    [ 'areas', 'The grand tour', 'Walk into all <strong>ten</strong> buildings, the lighthouse AI lab included.' ],
    [ 'contenu', 'Curious', 'Open <strong>ten</strong> different displays in the buildings.' ],
    [ 'patins', 'Eight wheels', 'Put on the skates (<strong>P</strong> key).' ],
    [ 'nage', 'Pool length', 'Swim in the pool or in the sea.' ],
    [ 'tourDePiste', 'Track lap', 'Run a full lap of the athletics track.' ],
    [ 'peche', 'Project angler', 'Fish <strong>five</strong> different projects from the end of the pier.' ],
    [ 'strike', 'Strike', 'Knock down all ten bowling pins in one go.' ],
    [ 'tourDeCircuit', 'Racer', 'Drive a full lap of the circuit, through every checkpoint.' ],
    [ 'carFoot', 'Top corner', 'Score <strong>three</strong> goals at Car-Foot, on the sports islet.' ],
    [ 'arretStand', 'Lightning stop', 'Make a pit stop at the circuit in under <strong>3 s</strong>.' ],
    [ 'sea', 'Diving', 'Go and see the fish, by car.' ],
    [ 'upsideDown', 'Turtle', 'End up on your roof.' ],
    [ 'frontFlip', 'Front flip', 'Do a front flip and land on all four wheels.' ],
    [ 'backFlip', 'Back flip', 'Do a back flip and land on all four wheels.' ],
    [ 'suspensions', 'Suspension', 'Make the car hop <strong>4</strong> times.' ],
    [ 'honk', 'Beep beep', 'Honk <strong>10</strong> times.' ],
    [ 'explosiveCrates', 'Demolition', 'Blow up all the explosive crates.' ],
    [ 'goHigh', 'Altitude', 'Climb to <strong>7 metres</strong>, at the top of the lookout.' ],
    [ 'phare', 'Lighthouse keeper', 'Fill the Lyon passport (<strong>ten</strong> stamps) and climb to the top of the lighthouse.' ],
    [ 'fullDay', 'A whole day', 'Stay for a full day.' ],
    [ 'distanceDriven', 'First kilometre', 'Drive <strong>1 km</strong>.' ],
    [ 'distanceDriven', 'Round the island', 'Drive <strong>10 km</strong>.' ],
    [ 'weatherRain', 'In the rain', 'Witness a shower.' ],
    [ 'weatherSnow', 'Snow', 'Witness a snowfall.' ],
    [ 'lightning', 'Struck', 'Get hit by lightning.' ],
    [ 'reset', 'Tidy up', 'Put everything back in place.' ],
    [ 'konami', 'Up up down down…', 'You know the rest.' ],
    [ 'debug', 'Under the hood', 'Open the debug panel.' ]
]

export default anglais
    ? donnees.map((a, i) => (EN[i]?.[0] === a[0] ? [ a[0], EN[i][1], EN[i][2], ...a.slice(3) ] : a))
    : donnees
