# Create a playable Adventure from a saved Build outline

Ask Buddy to turn a named outline or the latest saved Build document in the conversation into a new playable Adventure. Give the Adventure its own title. Open the returned link to start at the first scene.

Make uses write_document with kind adventure and mode from_outline. The new title is separate from outline_title, which names the saved source or stays null for the previous save. An unsuccessful edit in the same conversation does not replace that source. This includes a grounded Build suggestion request that returned discussion alone. A pending suggestion, competing document or new saved revision still needs its own resolution. The host resolves one authorized saved revision, then create_adventure accepts ordered title and prose pairs. The host allocates one spine beat and stable scene IDs, checks ordinary playable card boundaries and commits the Plan under the original World turn. The source is checked again at commit and stays unchanged. A competing Adventure title, changed outline or invalid cards cannot produce a successful save. Undo discards the unchanged Adventure without deleting the source.

This creates scene content. It does not start play, provision creatures, commit an encounter or create branching routes. Earlier readers cannot interpret a Plan creation receipt. Keep a compatible reader for recovery after new saves.

Edit uses edit_document for direct saves. After creation, refer to that Adventure and specify a scene title or parent. The first-card link is navigation only. Buddy can insert a scene under the parent, rename a scene, replace its body, or move a just-inserted scene before a sibling. Use the Adventure title to target a different saved Adventure. A request to review a change in the open editor remains a suggestion.

Build outlines may include the same simple, rectangular pipe tables supported by the editor. Aligned columns and incomplete rows still fail the save check.
