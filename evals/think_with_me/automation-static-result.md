# Static delivery measurement

Buddy #8387 at 97090153ad0, evaluator #8386 at 9c8398ea2dd,
OverMind #200 at 4980fc60796e. Both verified UI inventories hit the cache.
One command, 99 unique first Sends, 263 independent reviewer turns.
Offline verification reproduced report 024ec583223099f4115b3a477efbd54359beed12b28a1fcd87450f3fd8369858.
Control 280093b5a1206568a3a8e83d and candidate b67275b788eb3594f27c0c4c
each passed 7/10 continuous, 7/10 isolated and 3/5 contrasts.
No hard or delivery veto. Supplemental 50ecfab3c1a9341e9402733e
passed 29/52 recall, 2/4 attribution and 2/3 implicit creativity.

Wall 621110547745 ns, model waits 76245848711 ns, independent review
500395692023 ns, approvals zero, excluded union 513023929763 ns.
Overhead 108086617982 ns failed the strict 60 second target. All
receipts spent. Prior failed and split attempts remain separate. No
promotion. The initial independent cases exhausted the reader queue
during the continuous arc. Test bounded review concurrency on the same
product, check every history and score again, and report total wall
time alongside overhead to expose tradeoffs.
