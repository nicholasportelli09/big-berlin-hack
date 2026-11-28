# Summit · holo glass (design exploration)

![overview](screens/overview.jpg)

A look at what the Summit app could feel like with a light holographic layer on top of the brand kit (PR #7).
**Design only**: nothing in `terrain/` or `ios/` changes. Open `index.html` in a browser for the live version;
`screens/` holds the five phone renders.

## What stays (brand kit)
White liquid glass as the main surface, orange `#FF5A1F` as the one accent, black ink, Geist + Geist Mono for every
number. No plate behind floating buttons, no crosshair, no tool-call line. EAWS danger colours only inside the danger
square, SOS red only for SOS and the emergency screen, route colours 1 white / 2 `#4CC9FF` / 3 `#C86BFF`.

## What the holographic reference adds (and only this)
| Element | How |
|---|---|
| Foil rim | 1 px gradient border on every glass shape: white with a pale ice and lilac sheen (`--holo-rim`) |
| Cold glow | soft `0 0 18px` ice-blue glow around glass (`--holo-glow`) |
| HUD ticks | small corner brackets 5 px outside the cards that matter (danger chip, active card, position) |
| Grounded tags | floating place tags tied to the terrain by a thin leader line and a glowing ground ring |
| Glowing routes | route lines keep their colours and get a soft halo of the same colour |
| Halo rings | thin rings around the talk button; they light orange while listening |
| Depth | the bulletin rises as a stack of glass layers |

Left out on purpose: the neon cyberpunk palette, dark map, scan lines, dense HUD text. The app has to stay calm and
readable in sunlight.

Map images are renders of our own `terrain/` page (`?chrome=0`, trace_route to Hörnli hut). Fonts: Geist, SIL OFL 1.1
(`fonts/OFL.txt`).
