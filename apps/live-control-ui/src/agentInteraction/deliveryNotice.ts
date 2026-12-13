/** These are observations, never terminal failures or permission to resubmit. */
export function deliveryNotice(status: string) {
  if (status === 'checking') return 'Checking the saved reply…';
  if (status === 'unconfirmed') return 'Buddy lost contact before it could confirm the outcome. Your request is saved.';
  return null;
}
