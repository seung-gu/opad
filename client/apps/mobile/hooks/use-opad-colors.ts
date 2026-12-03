// import { useUnstableNativeVariable } from 'nativewind';

// export function useOpadColors() {
//   const accent = useUnstableNativeVariable('--accent');
//   const textDim = useUnstableNativeVariable('--text-dim');
//   const card = useUnstableNativeVariable('--card');
//   const borderCard = useUnstableNativeVariable('--card-border');
//   const foreground = useUnstableNativeVariable('--text');
//   const background = useUnstableNativeVariable('--bg');

//   return {
//     accent: typeof accent === 'string' ? accent : '#c75b3f',
//     textDim: typeof textDim === 'string' ? textDim : '#8b8478',
//     card: typeof card === 'string' ? card : '#171614',
//     borderCard: typeof borderCard === 'string' ? borderCard : '#2d2a25',
//     foreground: typeof foreground === 'string' ? foreground : '#d9d3c7',
//     background: typeof background === 'string' ? background : '#100f0e',
//   };
// }

import { opadColors } from '@opad/libs';

export function useOpadColors() {
  return {
    accent: opadColors.accent,
    textDim: opadColors.textDim,
    card: opadColors.card,
    borderCard: opadColors.cardBorder,
    foreground: opadColors.text,
    background: opadColors.bg,
  };
}