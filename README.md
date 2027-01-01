# Little World 
> See [littleworld.xyan.icu](https://littleworld.xyan.icu/)

A multiplayer sandbox and life-simulation game written in Java. It uses [libGDX](https://libgdx.com/) (LWJGL3 on the desktop) only as a thin platform layer for the window, OpenGL bindings, input events, file access and audio. The rendering pipeline, the GUI and the input handling are the project's own (see [libGDX: used and not used](#libgdx-used-and-not-used)). Players control characters in a procedurally generated block world. Characters have needs, an inventory and professions. They harvest, build, craft, cook, fish, keep animals and found settlements. The world runs on a server and is streamed to the clients chunk by chunk over a custom protocol.

## Features

### World and world generation
- Three-dimensional chunk world with several height levels and an underground. Depending on the world radius, the client loads a spherical or flat neighbourhood around the player.
- Seeded procedural generation based on noise (Joise, OpenSimplex, rift, ridge, cell and value noise) and coordinate transformations (radial, spline, scale).
- **Land forms:** flat land, plains, hills, plateaus, mountains, extreme mountains, cliffs, canyons, craters, karst, lake land, shallow sea, deep sea, deep-sea isles and atolls.
- **Climate zones:** tundra, taiga, savannah, grassland, jungle, ice desert, dry and hot desert, swamp, marsh and plains. On top of that come flora patterns (large woods, tree patches, forest isles, canyon trees), beaches, sand banks, ponds and water plants.
- **Underground:** cave systems (large, medium, ring and chasm caves) and ore deposits as veins, clusters, blobs and clouds.
- Chunks are persisted on the server.

### Climate, weather, time and light
- World time with day, night and a yearly cycle.
- Weather with rain and snow per chunk. Snow is stored per block; temperature, moisture and wind are taken into account. Rain can be triggered from the console.
- Seasons: trees and plants have separate textures for spring, summer, fall, winter and snow. Growth additionally depends on the point in the year.
- Ambient light per chunk and point lights, shading in shaders.
- Fire and burning (igniting fires and items).

### Vegetation and farming
- Plants and trees grow in stages. Requirements are light, soil, temperature, water and season. Too much wind damages them, quality and harvest yield depend on the growth conditions, and plants can spread.
- Sowing, plowing, harvesting, scything, picking and gathering. Trees can be felled, sawn and processed further (saw and convert-wood actions).
- Digging and ore mining.

### Characters, needs and abilities
- Playable characters with a customisable face and look (e.g. Xyan, Angel, Irina, Josh, Emilia, Lydia, Brad).
- Needs: hunger, tiredness/sleep, stamina and social contact. In addition there is a life cycle with ageing, breeding and birth.
- Professions and abilities: chopping, sawing, digging, picking, plowing, farming, fishing, cooking, animal care, crafting (wood, stone, ore/metal, glass, cloth, bone), sleeping, inventory, movement and chat. Abilities and tools decide what a character can do.
- Inventory with slots (back, left hand, right hand), weight and size limits, and containers.

### Crafting, cooking and building
- Data-driven recipes, crafting actions, upgrading and deconstruction of items, and a crafting power for workbenches.
- Cooking with a recipe book, cooking facilities, ingredients and a cooking puzzle in the HUD.
- Building templates (e.g. house, village, farm, church, tower, castle, restaurant, tent) that can be placed as construction projects.
- Doors, furniture (beds, chairs, shelves), ovens, looms, anvils, radios and TVs as objects. Crafting covers ores and bars (copper, iron, gold, mithril), cloth (cotton, linen, wool), food and drinks.

### Animals, hunting and fishing
- Pets and farm animals with young: dogs, cats, cows, horses, donkeys, goats, pigs, sheep (also black), guinea pigs, rabbits, chickens and ducks.
- Wild animals: bears (brown, polar), wolves (gray, arctic), birds, butterflies, crabs, fish and bees.
- Dedicated AI per species (e.g. dog, cat, cow, horse, bear, bird, fish, chicken, insects) with food search, A* path finding and random movement.
- Animal care: feeding, calling, caring, shearing, slaughtering. Animals mate, give birth and play.
- Traps (box trap, cage trap and others) catch animals; a resource quota per chunk limits the catch. Fishing uses tools and a fishing mechanic.

### User interface and sound
- Custom GUI system with frames for inventory, crafting, cooking, abilities, chat, citizens, entity info, surroundings, sowing, ring menu and login. It also has toasts, status bars and a world clock.
- Special renderers for underground, sky, weather and selection. Shaders for water with waves and for darkness, animations and zoom control.
- Sound: background music and themes, weather, movement, actions (eating, cooking, crafting, deconstruction, sleeping), falling trees, UI and per-entity sounds.
- Chat between players and a global world chat.

### Multiplayer, operation and monitoring
- Client/server with a custom protocol (login, request/listen/release chunks, mechanic commands, ping). The server persists chunks and user profiles including a login history.
- Each mechanic is split into a calculator and an executor part, connected through command bridges that run in-process or over the network.
- JMX monitoring for threads, task queues, connected clients, users and server control.
- Launcher with self-update, and an editor for single-player use.
