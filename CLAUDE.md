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
- Tools: test render, sync of parts, cubemap conversion and preview all work.

## Next steps
1. Export contract (Color, NormalGL, Roughness at 512) as a repeatable step.
2. More surfaces reusing the stage parts, and the model-texturing composer idea.
