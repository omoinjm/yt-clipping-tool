import { Composition } from "remotion";
import { GeneratedVideo } from "./GeneratedVideo";
import { ShortClip } from "./ShortClip";
import { generatedDurationInFrames, GENERATED_FPS } from "./generated";
import type { GeneratedVideoProps, ShortClipProps } from "./types";

const FPS = 30;

const defaultProps: ShortClipProps = {
  src: "clips/sample.mp4",
  durationSec: 10,
  hook: "This changes *everything*",
  captions: [
    { text: " This", startMs: 0, endMs: 400, timestampMs: 0, confidence: 1 },
    { text: " is", startMs: 400, endMs: 600, timestampMs: 400, confidence: 1 },
    { text: " a", startMs: 600, endMs: 700, timestampMs: 600, confidence: 1 },
    { text: " sample", startMs: 700, endMs: 1200, timestampMs: 700, confidence: 1 },
    { text: " caption.", startMs: 1200, endMs: 1800, timestampMs: 1200, confidence: 1 },
  ],
};

const generatedDefaultProps: GeneratedVideoProps = {
  videoId: "generated-example",
  durationSec: 12,
  template: "kinetic",
  scenes: [
    { kind: "text", start: 0, end: 4, text: "Small ideas", caption: "can change how we see the world." },
    { kind: "image", start: 4, end: 8, text: "Make it visual", caption: "Show the idea, not just the words." },
    { kind: "data", start: 8, end: 12, text: "Start today", caption: "One clear step is enough.", label: "The next step", value: "01" },
  ],
  narrationWords: [{ word: "Small", startMs: 0, endMs: 400 }],
};

export const RemotionRoot: React.FC = () => (
  <>
    <Composition
      id="ShortClip"
      component={ShortClip}
      width={1080}
      height={1920}
      fps={FPS}
      durationInFrames={defaultProps.durationSec * FPS}
      defaultProps={defaultProps}
      calculateMetadata={({ props }) => ({
        durationInFrames: Math.max(1, Math.floor(props.durationSec * FPS)),
      })}
    />
    <Composition
      id="GeneratedVideo"
      component={GeneratedVideo}
      width={1080}
      height={1920}
      fps={GENERATED_FPS}
      durationInFrames={generatedDurationInFrames(generatedDefaultProps)}
      defaultProps={generatedDefaultProps}
      calculateMetadata={({ props }) => ({
        durationInFrames: generatedDurationInFrames(props),
      })}
    />
  </>
);
