# Workshop thumbnails

`.metadata/thumbnail-release.png` is the release thumbnail and `.metadata/thumbnail.png` the dev
build's (with DEV BUILD under the list); `tools/upload.py` picks between them. Both come from
`src/v4.js`. `candidates/` holds the five first versions the thumbnail was chosen from:

- `v1_hansa_frame.png`: the Hansa loading screen in a gilded frame with a title plate
- `v2_fleet_ribbon.png`: Zheng He's harbour with a blue ribbon title
- `v3_classic_panel.png`: a dark blue panel with a gold frame and goods medallions
- `v4_ui_list.png`: the templates list over the market square (chosen)
- `v5_counting_house.png`: the counting house between the title and a row of goods

The art, icons and fonts all come from the game's files.

## Redrawing

The scripts use Node and read the game's files from `/mnt/eu5_gamefiles/game` (set `EU5_GAME_DIR`
to change it). They write to the git-ignored `local/thumbnail/`.

```
cd assets/thumbnail/src
npm install
node v4.js            # local/thumbnail/out/thumbnail-release.png
node v4.js --dev      # local/thumbnail/out/thumbnail.png
node shrink.js        # local/thumbnail/final/: palette PNGs under Steam's 1 MB preview limit
```

Then copy the two from `local/thumbnail/final/` to `.metadata/`. `v1.js` to `v5.js` redraw the
candidates the same way (`v4.js` draws the thumbnails). `grid.js` tiles DDS files into one image,
handy for browsing the game's art.

- `lib.js`: canvas, fonts, gold frame and lettering helpers
- `dds.js`: decodes the game's DDS textures (BC1, BC3, BC7)
- `loading.js`: flattens a loading screen's layers
