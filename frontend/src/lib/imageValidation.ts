import { ACCEPTED_IMAGE_TYPES, MAX_IMAGES_PER_REPORT, MAX_UPLOAD_SIZE } from './constants';

const ACCEPTED_EXTENSIONS = ['.jpg', '.jpeg', '.png', '.webp'];

export interface ImageValidationResult {
  validFiles: File[];
  error: string | null;
}

function isSupportedImageFile(file: File): boolean {
  const mime = (file.type || '').toLowerCase();
  if (mime) {
    return ACCEPTED_IMAGE_TYPES.includes(mime) || mime === 'image/jpg';
  }
  const lowerName = (file.name || '').toLowerCase();
  return ACCEPTED_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
}

export function validateImageFiles(
  existingFiles: File[],
  incomingFiles: FileList | File[],
  maxImages: number = MAX_IMAGES_PER_REPORT,
  maxSizeBytes: number = MAX_UPLOAD_SIZE
): ImageValidationResult {
  const incoming = Array.from(incomingFiles);
  if (incoming.length === 0) {
    return { validFiles: [], error: null };
  }

  if (existingFiles.length + incoming.length > maxImages) {
    return {
      validFiles: [],
      error: `You can upload a maximum of ${maxImages} images per report.`,
    };
  }

  const maxSizeMB = Math.round((maxSizeBytes / (1024 * 1024)) * 10) / 10;
  const validFiles: File[] = [];

  for (const file of incoming) {
    if (file.size <= 0) {
      return {
        validFiles: [],
        error: `"${file.name}" is empty and cannot be uploaded.`,
      };
    }

    if (!isSupportedImageFile(file)) {
      return {
        validFiles: [],
        error: `"${file.name}" is not an accepted format. Only JPG, PNG, and WEBP are supported.`,
      };
    }

    if (file.size > maxSizeBytes) {
      return {
        validFiles: [],
        error: `"${file.name}" exceeds the ${maxSizeMB}MB file size limit (${(file.size / (1024 * 1024)).toFixed(1)}MB).`,
      };
    }

    validFiles.push(file);
  }

  return { validFiles, error: null };
}
