import { createContext } from 'react';

export type DocumentImage = { src: string; alt: string; assetId?: string };

export const DocumentImageContext = createContext<((image: DocumentImage, trigger: HTMLElement) => void) | null>(null);
