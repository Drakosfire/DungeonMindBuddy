# Live retrieval pruning

ACTIVE under the December 1 inline retrieval goal. Serial successor to merged
#5424, based on `d5a284c9ab719ebd26139de82d067cbdfcd617c3` in the
graph-timeline-layouts checkout. No overlapping active Trace implementation
PR was found.

Own the retrieval stream's exclusion observer, its call after a validated
native selection is appended, the Build stream parser, and the inline beat
renderer and focused tests. Reuse explicit exclude votes. Show a readable
reason and bounded labels. Keep selection, capture, provider and storage
contracts unchanged. Verify the disabled observer does no projection, the
projection is bounded and isolated, and the browser presents the count and
reason as its own beat. Review the exact cumulative head before merge.
