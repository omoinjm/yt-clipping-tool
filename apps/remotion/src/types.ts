import type { Caption } from "@remotion/captions";
import type { HeaderStyle } from "./header";

export type ShortClipProps = {
  /** Path relative to apps/remotion/public, e.g. "clips/ep01-01.mp4" */
  src: string;
  durationSec: number;
  hook: string;
  /** Header style (validated with normalizeHeader); omitted = the default preset. */
  header?: HeaderStyle;
  captions: Caption[];
};

export type GeneratedTemplate = "kinetic" | "collage" | "data-card" | "sketch";
export type GeneratedSceneKind = "text" | "image" | "quote" | "data";

export type GeneratedScene = {
  kind: GeneratedSceneKind;
  start: number;
  end: number;
  text: string;
  caption: string;
  imageAsset?: string;
  label?: string;
  value?: string;
};

export type NarrationWord = {
  word: string;
  startMs: number;
  endMs: number;
};

export type GeneratedVideoProps = {
  videoId: string;
  durationSec: number;
  template: GeneratedTemplate;
  scenes: readonly GeneratedScene[];
  narrationWords?: readonly NarrationWord[];
  assets?: Readonly<Record<string, string>>;
  audioSrc?: string;
};
