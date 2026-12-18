# Changelog

All notable changes to this project are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-18

### Features

- Add smart compound demo with flutter app, 3d compound and flask backend ([523393e](https://github.com/Wehia-TK/smart-city/commit/523393eb85b2281509aad02ce77e543cf474f96f))
- Add emergency alerts, arrival notifications, energy monitor, announcements and analytics ([919baec](https://github.com/Wehia-TK/smart-city/commit/919baecbfc8a70e8180451118f99b2426c920e8a))
- **app:** Make the 3d compound live with gate queue, pedestrians, traffic lights and lighting ([36c2f54](https://github.com/Wehia-TK/smart-city/commit/36c2f5491834b894be80836cc6c553f7ca56e623))
- Add gated parking reservations, maintenance requests, unit billing and architecture page ([69ee262](https://github.com/Wehia-TK/smart-city/commit/69ee262686f7dcf4f120e0a7b5125711da975103))
- **parking:** Add free reservations, an own spot per unit and open visitor lot p3 ([c73b430](https://github.com/Wehia-TK/smart-city/commit/c73b430ee4cd69700372088cf106a993f388c55d))
- **devices:** Command transport with memory and redis backends ([aed3d01](https://github.com/Wehia-TK/smart-city/commit/aed3d01f457ff3cfcd4c4a7cbc311c30f04342fa))
- **api:** Device poll and ack endpoints ([1c78fb7](https://github.com/Wehia-TK/smart-city/commit/1c78fb7a27e9be0d3c53f774a2923c7c7976f781))
- **gate:** Open the gate and lot barriers on a granted scan ([72b3dd5](https://github.com/Wehia-TK/smart-city/commit/72b3dd575695f40d145c571409ce7339eb3d5452))
- **firmware:** Non-blocking barrier module ([4afb434](https://github.com/Wehia-TK/smart-city/commit/4afb43421967caeefa34fbf2dd27f07bf2751986))
- **firmware:** ESP32 node that opens the gate and lot barriers ([64e4008](https://github.com/Wehia-TK/smart-city/commit/64e4008381d53b0c018f4a1ca998788ae9eaeff4))
- **api:** Accept redis env vars with a custom prefix ([2783d7c](https://github.com/Wehia-TK/smart-city/commit/2783d7cd337cb5dd4878f78c5b959b09328a76cf))
- **firmware:** List visible wifi networks at boot ([ce73f94](https://github.com/Wehia-TK/smart-city/commit/ce73f946aa7c490946cea6b2fbecf8e6015b9b82))
- **hardware:** Add kicad schematic for the p1 node ([310e017](https://github.com/Wehia-TK/smart-city/commit/310e017fc8d0974f23885ad79fd44ec7cbf7197a))
- **parking:** Make p1 the only gated lot and reject unknown scanner locations ([4f207c3](https://github.com/Wehia-TK/smart-city/commit/4f207c3096571610b901c129f801fb266d9d4f53))
- **devices:** Report spot states and barrier faults inside the node poll ([3b17630](https://github.com/Wehia-TK/smart-city/commit/3b17630f890367e553f0129e7425aaf3ef820549))
- **parking:** Use live spot sensors and report barrier faults in the api ([4db9436](https://github.com/Wehia-TK/smart-city/commit/4db9436efc9ababb449cad15b037fdd5a5b2da9e))
- **app:** Show barrier sensor faults and treat p1 as the only gated lot ([d9548d9](https://github.com/Wehia-TK/smart-city/commit/d9548d97d535bf36a048bb3ec2ab7d56f2b3bb27))
- **firmware:** Add p1 spot sensors, leds, barrier interlocks, free exit and fault reporting ([59ae7a5](https://github.com/Wehia-TK/smart-city/commit/59ae7a559871172a5b55f869d668428d3b8fd440))
- **hardware:** Add access-node schematic, readme wiring and bom ([6be104f](https://github.com/Wehia-TK/smart-city/commit/6be104f5c42f9e909d8f4cbe00c38af064c51061))
- **hardware:** Draw every access-node signal as a wire with power symbols and bulk capacitor ([56e824b](https://github.com/Wehia-TK/smart-city/commit/56e824bc925b78615d8a0e9fbcdff6bff996dfa7))
- **hardware:** Use sg90 for both barrier arms with a 5 v 2 a servo supply ([77eb28f](https://github.com/Wehia-TK/smart-city/commit/77eb28fa78b2f0327f4b3c6b41e8c86fd97b6d3a))
- **model:** Add blender script for the 1:43 table-top demo model ([a78cb22](https://github.com/Wehia-TK/smart-city/commit/a78cb228c106afcac57f347703da96ed91cdbfa6))
- **hardware:** Use a common-cathode rgb led per spot ([3e6e060](https://github.com/Wehia-TK/smart-city/commit/3e6e0601486addd80994fcee748cadc079977522))
- **hardware:** Draw each spot led as one 4-pin rgb part ([fbcc9b7](https://github.com/Wehia-TK/smart-city/commit/fbcc9b7253ff61d68495ab6d4d68e126c5b69cf6))
- **hardware:** Add top-level kicad project with access, street and home nodes ([3035d0b](https://github.com/Wehia-TK/smart-city/commit/3035d0ba5f619ae1c5f32ba6870dc1d069559950))
- **firmware:** Support common-anode spot leds and move p1-04 to gpio 34 and 14 ([e835e44](https://github.com/Wehia-TK/smart-city/commit/e835e44626565f389698a1f72187e0d38e9716ac))
- **pcb:** Add 2-layer parking-node carrier board with gerbers and 3d renders ([8b42a9f](https://github.com/Wehia-TK/smart-city/commit/8b42a9ff0973c5592ca18a09c2f31df5977a0732))

### Bug fixes

- **app:** Stop my home switches flipping back and warn when vercel storage is not shared ([0f51207](https://github.com/Wehia-TK/smart-city/commit/0f5120726a2e7d32776e50a5618d1c0caa2a992b))
- **app:** Stop the delivery reject and let-them-in buttons glitching ([ab0fa0a](https://github.com/Wehia-TK/smart-city/commit/ab0fa0a0652449b6b5c74aaffcb89dd02c5491f3))
- **gate:** Address review findings on manual and courier opens, networking and polling ([ff90bb9](https://github.com/Wehia-TK/smart-city/commit/ff90bb9a436841bd1a58c4c3edfd3c4a0de0c173))
- **api:** Keep serving when redis is down and report it on /api/health ([c0589c6](https://github.com/Wehia-TK/smart-city/commit/c0589c631894d67664824bc5c6c755bad343d8fe))
- **firmware:** Stop restarting wifi mid-attempt and log the disconnect reason ([60170e3](https://github.com/Wehia-TK/smart-city/commit/60170e3bb361cf89eef39ecf3bb64904b117235d))
- **devices:** Tolerate whitespace and quotes in device keys and show key count on health ([c68fc2f](https://github.com/Wehia-TK/smart-city/commit/c68fc2fb5f6b53a5e7bde0ae37d292ce572495dc))
- **firmware:** Address review findings on reboot over a car, exit hold cap and sensor freshness ([5e71126](https://github.com/Wehia-TK/smart-city/commit/5e7112676343b60dcf571b10f88f9b49b1c9fa89))
- **firmware:** Add boot sensor report and led self-test, move p1-04 back to d14 and d2 ([57e9c16](https://github.com/Wehia-TK/smart-city/commit/57e9c166ad4da5ea4d9f491df286544091a9fc0e))
- **hardware:** Match the parking schematic to the bench build ([899fb5f](https://github.com/Wehia-TK/smart-city/commit/899fb5f870cbb9d377372fcdeba1f314c56c5c87))
- **firmware:** Cut the servo signal after each move so idle servos cannot creep ([72413e7](https://github.com/Wehia-TK/smart-city/commit/72413e7efd735f75e52d3575cd7279c13ff14d5d))
- Keep unix line endings for git hooks ([64d0477](https://github.com/Wehia-TK/smart-city/commit/64d047749e24971e0cf53d9ea3eba2c25c7b1a02))

### Performance

- **app:** Decode gate scanner qr codes in a web worker to keep the 3d view smooth ([043053b](https://github.com/Wehia-TK/smart-city/commit/043053bf8a5174a3d94b5fb5c95e2b726f2fb478))

### Documentation

- **hardware:** Add per-module bill of materials with egyptian prices ([35ec951](https://github.com/Wehia-TK/smart-city/commit/35ec951fbce312558d70da9404f86b0734f93267))
- **hardware:** Add blank lines before bom lists so they render as lists ([ca6fafb](https://github.com/Wehia-TK/smart-city/commit/ca6fafb381922dc4ac826874e5cdb2fec18f8e88))
- Add esp32 barrier design and implementation plan ([1f3acf8](https://github.com/Wehia-TK/smart-city/commit/1f3acf83f7f75666a6412fc31e8a2db7bfc5a83b))
- Note that manual open and courier approval also lift the real gate ([0eda67d](https://github.com/Wehia-TK/smart-city/commit/0eda67df43f814aecd65c7cd76660d6c8581ed85))
- **firmware:** Record the esp32 core 4.0.0 build and library versions ([41ff840](https://github.com/Wehia-TK/smart-city/commit/41ff840ce563cd2c811092b1a6aa30079cf8bcba))
- **firmware:** Use core 3.3.13, record the bench run and add wifi troubleshooting ([cb4518c](https://github.com/Wehia-TK/smart-city/commit/cb4518c5b26085ec0efb2bbc5e2df06cfb3dff9d))
- **firmware:** Record the first full scan-to-servo run on the hosted app ([f7134da](https://github.com/Wehia-TK/smart-city/commit/f7134da6e2fb72816bbc66ef78e74cecd0e0fa17))
- Add access-node design for spot sensors, leds, interlocks and free exit ([d3af0ac](https://github.com/Wehia-TK/smart-city/commit/d3af0ac0c9fba1fc2b53f7b2dcddb78f31d5915f))
- Make p1 the only gated lot with leds straight on gpio in the access-node design ([8951e7e](https://github.com/Wehia-TK/smart-city/commit/8951e7ea524b30dc581295b6929a6c01be96427c))
- Add access-node implementation plan ([4036a6b](https://github.com/Wehia-TK/smart-city/commit/4036a6b712dde91efd377eb0433c98e690e6f56e))
- Add devops plan for azure, terraform, pipelines and documentation (#2) ([84a16a0](https://github.com/Wehia-TK/smart-city/commit/84a16a04e791fdf3bb92ba4deee67d798f1e55ac))
- Add documentation structure and architecture decision records (#3) ([d7247d4](https://github.com/Wehia-TK/smart-city/commit/d7247d49d62c229ec3c82027e2ae9784bc63c1ba))

### Maintenance

- Adopt gitflow branching and conventional commits ([17a509d](https://github.com/Wehia-TK/smart-city/commit/17a509d0aff31620b8ff7ff84b8144189df295d4))
- Add github governance, dependabot and release automation (#1) ([faff82d](https://github.com/Wehia-TK/smart-city/commit/faff82d18e2a3801bc370d0db27e1bc5ed00f5c7))

