# ONBOARD: Correct World menu expanded states

Status: WITHDRAWN before implementation. The proposed diagnosis was incorrect: both entry points open the same panel containing the World list and the creation form, in different orders. No product change or PR was made. The branch carries no active write lease.

The World switcher's expanded state describes that shared panel. Any change to its disclosure semantics should account for both controls referencing the same visible panel, rather than claiming the selection list is hidden.
