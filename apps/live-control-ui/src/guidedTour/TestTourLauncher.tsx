import './guidedTour.css';
/** Test-only access to retained tour logic after the product entry is retired. */
import {useGuidedTour} from './GuidedTour';

export function TestTourLauncher() {
  const tour = useGuidedTour();
  if (!tour) return null;
  return <button type="button" onClick={() => {
    if (tour.entryLabel === 'Start tour' || tour.entryLabel === 'Resume tour') tour.teach();
    else tour.open();
  }}>{tour.entryLabel}</button>;
}
