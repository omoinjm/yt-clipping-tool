import { AbsoluteFill, Audio, Img, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Captions } from "./Captions";
import { fontFamily } from "./font";
import { generatedDurationInFrames, sceneDurationInFrames, sceneStartInFrames } from "./generated";
import type { GeneratedScene, GeneratedTemplate, GeneratedVideoProps } from "./types";

const colors = {
  ink: "#101828",
  paper: "#F8F5EF",
  yellow: "#FFD84D",
  pink: "#F43F5E",
  blue: "#2563EB",
};

const SceneFrame: React.FC<{ scene: GeneratedScene; template: GeneratedTemplate; assets?: Readonly<Record<string, string>> }> = ({ scene, template, assets }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const progress = interpolate(frame, [0, Math.min(12, sceneDurationInFrames(scene, fps))], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const image = scene.imageAsset ? staticFile(assets?.[scene.imageAsset] ?? scene.imageAsset) : null;

  if (template === "sketch") {
    return (
      <AbsoluteFill style={{ padding: 82, justifyContent: "center", backgroundColor: "#FFFDF7" }}>
        <div
          style={{
            border: "5px solid #1F2937",
            borderRadius: 28,
            padding: "90px 54px 72px",
            backgroundColor: "#FFFDF7",
            transform: `rotate(${interpolate(progress, [0, 1], [-1.5, 0])}deg)`,
            boxShadow: "10px 12px 0 #F9C74F",
          }}
        >
          <svg viewBox="0 0 900 220" width="100%" height="220" role="img" aria-label="Animated hand-drawn underline">
            <path
              d="M25 168 C165 116 238 192 355 145 S568 109 690 150 S810 181 875 128"
              fill="none"
              stroke="#F43F5E"
              strokeWidth="12"
              strokeLinecap="round"
              strokeDasharray="900"
              strokeDashoffset={900 * (1 - progress)}
            />
          </svg>
          <div
            style={{
              fontFamily: "Comic Sans MS, cursive",
              fontSize: 92,
              lineHeight: 1.05,
              fontWeight: 700,
              color: colors.ink,
              marginTop: -92,
              position: "relative",
            }}
          >
            {scene.text}
          </div>
          <div style={{ fontFamily: "Comic Sans MS, cursive", fontSize: 40, lineHeight: 1.2, color: "#4B5563", marginTop: 64 }}>
            {scene.caption}
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  if (template === "data-card" || scene.kind === "data") {
    return (
      <AbsoluteFill style={{ padding: 100, justifyContent: "center", backgroundColor: colors.paper }}>
        <div style={{ border: `8px solid ${colors.ink}`, borderRadius: 36, padding: 56, backgroundColor: colors.yellow, transform: `scale(${0.92 + progress * 0.08})`, boxShadow: "18px 18px 0 #101828" }}>
          <div style={{ fontFamily, fontSize: 44, fontWeight: 700, textTransform: "uppercase", letterSpacing: 3 }}>{scene.label || "Key fact"}</div>
          <div style={{ fontFamily, fontSize: 150, lineHeight: 0.95, fontWeight: 900, color: colors.ink, marginTop: 24 }}>{scene.value || scene.text}</div>
          <div style={{ fontFamily, fontSize: 40, lineHeight: 1.15, marginTop: 34 }}>{scene.caption}</div>
        </div>
      </AbsoluteFill>
    );
  }

  if (template === "collage" || scene.kind === "image") {
    return (
      <AbsoluteFill style={{ padding: 74, justifyContent: "center", backgroundColor: "#E8E4DC" }}>
        <div style={{ transform: `rotate(${interpolate(progress, [0, 1], [-3, 0])}deg)`, backgroundColor: "white", padding: 22, boxShadow: "14px 18px 0 rgba(16,24,40,0.2)" }}>
          {image ? <Img src={image} style={{ width: "100%", height: 900, objectFit: "cover" }} /> : <div style={{ height: 900, background: `linear-gradient(135deg, ${colors.blue}, ${colors.pink})` }} />}
          <div style={{ fontFamily, fontSize: 52, fontWeight: 900, lineHeight: 1, padding: "28px 12px 12px", color: colors.ink }}>{scene.text}</div>
        </div>
        <div style={{ fontFamily, fontSize: 34, fontWeight: 700, marginTop: 44, textAlign: "center", color: colors.ink }}>{scene.caption}</div>
      </AbsoluteFill>
    );
  }

  return (
    <AbsoluteFill style={{ padding: 90, justifyContent: "center", backgroundColor: colors.ink }}>
      <div style={{ fontFamily, fontSize: 112, lineHeight: 0.98, fontWeight: 900, color: "white", transform: `translateY(${(1 - progress) * 70}px)`, opacity: progress }}>
        {scene.text}
      </div>
      <div style={{ fontFamily, fontSize: 42, lineHeight: 1.2, color: colors.yellow, marginTop: 48, opacity: progress }}>{scene.caption}</div>
    </AbsoluteFill>
  );
};

export const GeneratedVideo: React.FC<GeneratedVideoProps> = ({ template, scenes, assets, audioSrc, narrationWords }) => (
  <AbsoluteFill style={{ backgroundColor: colors.paper }}>
    {audioSrc ? <Audio src={staticFile(audioSrc)} /> : null}
    {narrationWords?.length ? (
      <Captions captions={narrationWords.map((w) => ({
        text: ` ${w.word}`,
        startMs: w.startMs,
        endMs: Math.max(w.startMs + 1, w.endMs),
        timestampMs: w.startMs,
        confidence: 1,
      }))} />
    ) : null}
    {scenes.map((scene, index) => (
      <Sequence
        key={`${scene.start}-${index}`}
        from={sceneStartInFrames(scene)}
        durationInFrames={sceneDurationInFrames(scene)}
        layout="none"
      >
        <SceneFrame scene={scene} template={template} assets={assets} />
      </Sequence>
    ))}
  </AbsoluteFill>
);

export { generatedDurationInFrames };
