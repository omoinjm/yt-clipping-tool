import type { GeneratedScene, GeneratedVideoProps } from "./types";

export const GENERATED_FPS = 30;

export const secondsToFrames = (seconds: number, fps = GENERATED_FPS): number =>
  Math.max(0, Math.round(seconds * fps));

export const sceneDurationInFrames = (scene: GeneratedScene, fps = GENERATED_FPS): number =>
  Math.max(1, secondsToFrames(scene.end - scene.start, fps));

export const generatedDurationInFrames = (props: Pick<GeneratedVideoProps, "durationSec">, fps = GENERATED_FPS): number =>
  Math.max(1, secondsToFrames(props.durationSec, fps));

export const sceneStartInFrames = (scene: GeneratedScene, fps = GENERATED_FPS): number =>
  secondsToFrames(scene.start, fps);
