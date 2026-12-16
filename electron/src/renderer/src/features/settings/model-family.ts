import {
  AudioLinesIcon,
  BrainCircuitIcon,
  ClapperboardIcon,
  FilmIcon,
  KeyboardIcon,
  LanguagesIcon,
  MicIcon,
  UsersRoundIcon,
  type LucideIcon,
} from 'lucide-react';

export const modelFamilies = [
  'tts',
  'asr',
  'dictation',
  'diarisation',
  'translation',
  'llm',
  'script_scene',
  'video',
] as const;

export type ModelFamily = (typeof modelFamilies)[number];

export const familyIcons: Record<ModelFamily, LucideIcon> = {
  tts: AudioLinesIcon,
  asr: MicIcon,
  dictation: KeyboardIcon,
  diarisation: UsersRoundIcon,
  translation: LanguagesIcon,
  llm: BrainCircuitIcon,
  script_scene: ClapperboardIcon,
  video: FilmIcon,
};
