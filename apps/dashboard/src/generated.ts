const ID_RE = /^[a-z0-9][a-z0-9_-]{1,40}$/;
const IMAGE_EXTS = [".jpg", ".jpeg", ".png", ".webp"];

export function generatedAssetKey(id: string, filename: string): string | null {
  const cleanId = id.toLowerCase();
  const dot = filename.lastIndexOf(".");
  const ext = dot >= 0 ? filename.slice(dot).toLowerCase() : "";
  const stem = filename.slice(0, dot >= 0 ? dot : filename.length)
    .toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60);
  if (!ID_RE.test(cleanId) || !stem || !IMAGE_EXTS.includes(ext)) return null;
  return `generated/${cleanId}/assets/${crypto.randomUUID()}-${stem}${ext}`;
}

export function isGeneratedAssetKey(id: string, key: string): boolean {
  return ID_RE.test(id) && key.startsWith(`generated/${id}/assets/`) &&
    IMAGE_EXTS.some((ext) => key.endsWith(ext));
}

export function isAnyGeneratedAssetKey(key: string): boolean {
  const [, id, assets, filename] = key.split("/");
  return !!filename && assets === "assets" && ID_RE.test(id) && IMAGE_EXTS.some((ext) => filename.endsWith(ext));
}
