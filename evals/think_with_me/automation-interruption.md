# First conversation timing attempt

Buddy #8381 at 868d14963961, reviewed OverMind #198 at 970f0295329e.
An initial check rejected an unrelated browser change on main before dispatch.
The exact reviewed ref then ran once. Control 29b62647aef92a84fa39b2cc
and candidate ba0c9f1825e08f6900529d2a are failed receipts. The control
saved B01–03 and the candidate B01–04. No missing values filled, no
supplemental release and no qualification result. All earlier holds remain.

Control B03 stopped at the mandatory Adventure reload. It showed Could not
load Prep, just like the previous control B06. Sixty fast model-free reloads
passed. A delayed local probe captured Chromium ERR_NETWORK_CHANGED on
lazy modules. The original error did not retain that detail. The session
template lookup also returned 409 on successful reloads.

Cold command readiness took 28.95 seconds and the first model header
wait started 52.56 seconds after entry. The measured gaps already exceeded
70 seconds before the interrupted run closed. Test verified local assets
and reuse byte-identical registered builds separately. Preserve every
position, both original arms, the hard reload check and the order of
40 then 59. No replay of an interrupted receipt and no pooled results.
