# Material Maker workspace

Where procedural textures are authored once and reused by any project. Projects only ever receive exported textures, never graphs.

## Goal
A reusable material pipeline: shared building blocks (`Library`), finished graphs (`Textures`), staged exports (`Exports`). First consumer is a Unity game; more projects may follow.

## Rules
- Nothing in here refers to a specific project. A look a project needs is a named style in `Library\Styles`.
- Edit graphs only when they are closed in Material Maker (it does not live-reload).
- `Exports`, `Sandbox` and `Preview\Renders` are disposable; never the only copy of anything.
- Materials are chains of labelled stage parts; shaping lives in `Library`, colours and values live in each material. Update variants with the sync tool, never by hand-copying nodes.

## Status
- Surfaces: `Planks_Wood_Stylized_01` and `Bricks_Clay_Stylized_01`, both chains of stage parts from `Library\Painted` (obsolete test: `Planks_Wood_Stylized_02`).
- Cubemaps for the retro shaders: `Textures\Cubemaps\Cubemap_Retro_N64_Shine_01` and `..._Speckles_01` (custom GLSL graphs; export the square file, then `mm_cubemap` makes the 384x64 strip; `mm_cubemap_preview` checks it). Shine is in the game; Speckles strip is in `Exports`, not yet copied.
- Export: part `Library\Tools\Export\Export_Standard_v1` writes the contract files (Color, NormalGL, Roughness at 512) from File > Export; wired into both surfaces (Color from Painted Colour, NormalGL and Roughness from Surface Maps). The app writes next to the .ptex, so pick `Exports\Unity\Surfaces\<Name>\` as the target folder. Planks and bricks were export-tested (identical to the Material node's own Unity maps).
- Glass: `Textures\Surfaces\Glass\Glass_Stained_Stylized_01` (leaded stained window) from parts in `Library\Glass` (Pane Layout, Glass Colour, Glass Surface). Export writes `_Opacity` as its own map (the standard; Color stays opaque); `mm_bake_opacity` on the export folder is optional, only for a shader that reads albedo alpha. The game's transparent shader needs an Opacity Map added (Dragon's). Next glass: frost/cloudy add-on parts, clear hammered glass, bottle and dinnerware glass.
- Tools: test render, sync of parts, cubemap conversion and preview all work.

## Next steps
1. (done) Export contract in both surfaces.
2. More surfaces reusing the stage parts, and the model-texturing composer idea.
