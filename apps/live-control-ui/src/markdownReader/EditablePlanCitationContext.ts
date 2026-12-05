import { createContext } from 'react';

export const EditablePlanCitationContext = createContext<((reference: {
  refId: string;
  label: string;
  trigger: HTMLButtonElement;
}) => void) | null>(null);
