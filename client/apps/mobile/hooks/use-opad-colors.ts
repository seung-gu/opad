import { opadColors } from '@opad/libs';

const colors = {
  accent: opadColors.accent,
  textDim: opadColors.textDim,
  card: opadColors.card,
  borderCard: opadColors.cardBorder,
  foreground: opadColors.text,
  background: opadColors.bg,
} as const;

export function useOpadColors() {
  return colors;
}