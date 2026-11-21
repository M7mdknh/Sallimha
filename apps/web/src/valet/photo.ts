import { ApiError } from "../api/client";

const MAX_EDGE = 1600;
// What the server accepts (settings.MEDIA_ALLOWED_TYPES, MEDIA_MAX_BYTES).
const ALLOWED = new Set(["image/jpeg", "image/png", "image/webp"]);
const MAX_BYTES = 10 * 1024 * 1024;

/** The original file, only when the server would accept it; otherwise a refusal the valet can act on (B08-05). */
function original(file: File): Blob {
  if (!ALLOWED.has(file.type) || file.size > MAX_BYTES) throw new ApiError(415, "media_type_not_allowed");
  return file;
}

/** Smaller JPEG for venue networks: upright (camera orientation applied), longest edge 1600 px. When the browser
 *  cannot decode or re-encode the picture (for example HEIF on some phones), the original is sent only if the server
 *  accepts its type and size; a canvas the phone will not draw on is a failure, never a blank photo. */
export async function preparePhoto(file: File): Promise<Blob> {
  let bitmap: ImageBitmap;
  try {
    bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
  } catch {
    return original(file);
  }
  const scale = Math.min(1, MAX_EDGE / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  const context = canvas.getContext("2d");
  if (!context) {
    bitmap.close();
    throw new ApiError(422, "photo_unreadable"); // iOS returns no context past its canvas-memory limit
  }
  context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.82));
  return blob ?? original(file);
}
