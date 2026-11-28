import {act, fireEvent, render, screen} from '@testing-library/react';
import {expect, it, vi} from 'vitest';
import {BuildGeneratedImageReview} from './BuildGeneratedImageReview';
import type {BuildComposeBridge, BuildGeneratedImagePlacement, PreparedBuildGeneratedImage} from './buildComposeBridge';

vi.mock('../media/useSavedMediaImage', () => ({
  useSavedMediaImage: () => ({url: null}),
}));

it('shows the bound paragraph and refuses Apply after the conversation pointer changes', async () => {
  const placement = {
    asset_id: '34ddb176-487b-4efc-b01b-a8950a49446b',
    alt: 'Copper roof',
    anchor_text: 'The roof is copper.',
    boundary: {operation: 'insert_after'},
    conversation_id: '423a5099-54be-4526-aef6-48dc80265c20',
    pointer_revision: 1,
  } as BuildGeneratedImagePlacement;
  let resolve!: (prepared: PreparedBuildGeneratedImage) => void;
  const prepareGeneratedImage = vi.fn(() => new Promise<PreparedBuildGeneratedImage>(done => { resolve = done; }));
  const applyGeneratedImage = vi.fn();
  const bridge = {prepareGeneratedImage, applyGeneratedImage} as unknown as BuildComposeBridge;
  let pointerRevision = 1;
  render(<BuildGeneratedImageReview bridge={bridge} placement={placement}
    isCurrent={() => pointerRevision === placement.pointer_revision}/>);
  expect(screen.getByText('Place after this paragraph')).toBeVisible();
  expect(screen.getByText(placement.anchor_text)).toBeVisible();
  fireEvent.click(screen.getByRole('button', {name: 'Apply image placement'}));
  expect(prepareGeneratedImage).toHaveBeenCalledWith(placement);
  pointerRevision = 3; // Away and back to the same conversation.
  await act(async () => resolve({} as PreparedBuildGeneratedImage));
  expect(applyGeneratedImage).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', {name: 'Apply image placement'}));
  expect(prepareGeneratedImage).toHaveBeenCalledTimes(1);
});
