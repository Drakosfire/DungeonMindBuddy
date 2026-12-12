import "./GraphReviewPublicationReview.css";
import type {ExactRunReviewAssertion} from '../../api/types';
import type {ReviewSemantics} from './candidateReviewSemantics';

export function CandidateReviewSemantics({assertion, semantics}: {
  assertion: ExactRunReviewAssertion; semantics: ReviewSemantics;
}) {
  return <span className="graph-review-extract-promote-item-summary">
    <strong>{semantics.describe(assertion)}</strong>
    {!semantics.ready(assertion) ? <span> · Structured meaning is unresolved; review cannot authorize this change.</span> : null}
  </span>;
}
