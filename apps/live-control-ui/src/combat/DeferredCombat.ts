import { deferredComponent } from '../ui/deferredComponent';

export const DeferredCombat = deferredComponent(
  () => import('../surface/modules/CombatRosterModule').then(module => ({ default: module.CombatRosterModule })),
  'Combat',
);
