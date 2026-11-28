export const voices = [
  {
    id: 'Sulafat',
    locale: 'fa',
    gender: 'female',
    style: 'intimate',
    tone: 'Warm',
    rank: 1,
  },
  {
    id: 'Vindemiatrix',
    locale: 'fa',
    gender: 'female',
    style: 'intimate',
    tone: 'Gentle',
    rank: 2,
  },
  {
    id: 'Charon',
    locale: 'fa',
    gender: 'male',
    style: 'formal',
    tone: 'Informative',
    rank: 1,
  },
  { id: 'Orus', locale: 'fa', gender: 'male', style: 'formal', tone: 'Firm', rank: 2 },
  {
    id: 'Achernar',
    locale: 'en',
    gender: 'female',
    style: 'intimate',
    tone: 'Soft',
    rank: 1,
  },
  {
    id: 'Rasalgethi',
    locale: 'en',
    gender: 'male',
    style: 'formal',
    tone: 'Informative',
    rank: 1,
  },
] as const;

export type VoiceId = (typeof voices)[number]['id'];
