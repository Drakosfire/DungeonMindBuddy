# Retire the Edit and Tools drawers

Remove both edge tabs across Buddy. Keep document actions with the document and tool launchers with the task that uses them. Existing tool views and the shared projection that opens them can remain when a direct caller needs them.

## Mounts and action inventory

| Surface | Edit inventory | Tools inventory | Proposed placement |
| --- | --- | --- | --- |
| Build | Save, layout actions, editor formatting and insertion | Find existing object, Rules Lookup, Statblocks | Keep Save and layout on the existing document controls. Put any drawer-only formatting or insertion in the editor toolbar. Use the existing Link node entry for object search if it preserves find and insert behavior. Offer Statblocks with Build’s creation or insertion controls and Rules Lookup through document references. |
| Plan | Save, playable structure and heading promotion, option destinations, text format, roll table, statblock, World reference and callout insertion | Rules Lookup, scene encounter, Statblocks | Move playable structure and option destinations to the document’s selected scene or option controls. Place formatting and insertion in the document editor. Keep encounter and statblock launchers with scene preparation. Place Rules Lookup in the reference workflow. |
| Play | No published edit commands | Rules Lookup, Combat for eligible runs, prepared tables when present | Put encounter and roll actions next to the active scene. Keep Rules Lookup in the Play reference workflow. Preserve the current run and fork availability checks. |
| Local World | Edit title, save in browser | Export package | Use inline title edit and save, with Export package next to the World’s existing file actions. |
| Local Live Control | No published edit commands | Inspector | Place Inspector on the existing Live Control header. |
| Combat, Graph, Home and Ingest | Shared mount, no surface-specific drawer inventory found | Shared mount, no surface-specific drawer inventory found | Remove the shared mount without adding controls. Verify that workspace navigation and ordinary actions still open. |

The current shared mounts are `AppChrome` for Edit and `LocalWorkspace` for Tools. Their inventory comes from surface interaction publications and the AppChrome compatibility fragment. Before removing each row, check its runtime variants and all supplied editor sections, including nested panels. The shared publication also carries canvas, agent context and projections consumed outside the drawers.

Both drawers register capture-phase Escape handlers. Remove their handlers and focus restoration with the drawers. Retain Escape behavior for dialogs that still open through direct controls, and return focus to the control that launched each dialog.

## Delivery order and proof

1. **Build authoring.** Verify existing Save and layout with a saved document and expose any drawer-only editor commands at their document entry. Keep document identity, revision and read-only checks. Test a keyboard-driven edit and save/reopen.
2. **Plan and local Edit callers.** Land the Plan document controls and local title controls in separate PRs if they can ship independently. Verify heading promotion, option destinations and insertion against the selected Plan, and verify the title is saved to the intended local World. Remove the drawer mount after its last caller migrates.
3. **Tools callers.** Move direct launchers by surface. Reuse the existing scoped actions and tool views. Verify Build object lookup and linking, Plan encounter and statblocks, Play tables and Combat, and local Inspector and export. Confirm overlays return focus to their own trigger and honor World, document and run changes.
4. **Delete shared drawer code.** After the dependent slices land, remove drawer components, drawer-only publication fields and compatibility adapters, styles, keyboard handlers, and test fixtures. Keep leases and guards used by agent or projection callers. Verify references from production source, test suites and Storybook.
5. **Hosted verification.** Check Build and Plan with saved content and a blank canvas, Play with an admitted run, and Home, Graph, Ingest and Combat with ordinary navigation. Verify locally scoped controls on their local routes. Record the serving revision and verified paths in the backlog.
