import React, { useEffect, useRef, useState } from 'react';
import { Upload, X, AlertCircle } from 'lucide-react';
import { validateImageFiles } from '@/lib/imageValidation';
import { MAX_IMAGES_PER_REPORT } from '@/lib/constants';

export interface ImageUploadProps {
  images: File[];
  onChange: (images: File[]) => void;
  maxImages?: number;
  maxSizeMB?: number;
  disabled?: boolean;
}

export const ImageUpload: React.FC<ImageUploadProps> = ({
  images,
  onChange,
  maxImages = MAX_IMAGES_PER_REPORT,
  maxSizeMB = 5,
  disabled = false,
}) => {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const urlCacheRef = useRef<Map<File, string>>(new Map());
  const [previewMap, setPreviewMap] = useState<Map<File, string>>(new Map());
  const [dragActive, setDragActive] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const cache = urlCacheRef.current;
    const currentFiles = new Set(images);

    // Revoke URLs for files that were removed
    for (const [file, url] of cache.entries()) {
      if (!currentFiles.has(file)) {
        URL.revokeObjectURL(url);
        cache.delete(file);
      }
    }

    // Create URLs only for newly added files
    for (const file of images) {
      if (!cache.has(file)) {
        cache.set(file, URL.createObjectURL(file));
      }
    }

    setPreviewMap(new Map(cache));
  }, [images]);

  useEffect(() => {
    const cache = urlCacheRef.current;
    return () => {
      for (const url of cache.values()) {
        URL.revokeObjectURL(url);
      }
      cache.clear();
    };
  }, []);

  const validateAndAddFiles = (newFiles: FileList | File[]) => {
    setError(null);
    const maxSizeBytes = maxSizeMB * 1024 * 1024;
    const { validFiles, error: validationError } = validateImageFiles(
      images,
      newFiles,
      maxImages,
      maxSizeBytes
    );

    if (validationError) {
      setError(validationError);
      return;
    }

    if (validFiles.length > 0) {
      onChange([...images, ...validFiles]);
    }
  };

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (disabled) return;
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (disabled) return;
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      validateAndAddFiles(e.dataTransfer.files);
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      validateAndAddFiles(e.target.files);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  const handleRemove = (index: number) => {
    const updated = images.filter((_, i) => i !== index);
    onChange(updated);
    setError(null);
  };

  return (
    <div className="space-y-4">
      {/* Hidden File Input */}
      <input
        ref={fileInputRef}
        type="file"
        multiple
        accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
        aria-label="Upload item photographs"
        className="hidden"
        onChange={handleFileChange}
        disabled={disabled || images.length >= maxImages}
      />

      {/* Drag & Drop Area */}
      {images.length < maxImages && (
        <div
          onDragEnter={handleDrag}
          onDragOver={handleDrag}
          onDragLeave={handleDrag}
          onDrop={handleDrop}
          onClick={() => !disabled && fileInputRef.current?.click()}
          className={`relative border-2 border-dashed rounded-2xl p-6 text-center cursor-pointer transition-all duration-200 ${
            dragActive
              ? 'border-[#E9C68A] bg-[#E9C68A]/10 scale-[0.99]'
              : 'border-[#A77A67]/40 hover:border-[#E9C68A]/60 bg-[#24151D]/40 hover:bg-[#24151D]/70'
          } ${disabled ? 'opacity-50 cursor-not-allowed' : ''}`}
        >
          <div className="flex flex-col items-center justify-center space-y-2">
            <div className="w-12 h-12 rounded-2xl bg-[#E9C68A]/10 border border-[#E9C68A]/30 flex items-center justify-center text-[#E9C68A]">
              <Upload className="w-6 h-6" />
            </div>
            <div className="space-y-1">
              <p className="text-sm font-medium text-[#F4EAD8]">
                Drag and drop photographs here, or <span className="text-[#E9C68A] underline">browse</span>
              </p>
              <p className="text-xs text-[#DCC5A3]/70">
                JPG, JPEG, PNG, or WEBP &bull; Max {maxSizeMB}MB each &bull; Up to {maxImages} images
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Error alert */}
      {error && (
        <div className="flex items-center gap-2 p-3 rounded-xl bg-red-900/30 border border-red-500/40 text-red-200 text-xs">
          <AlertCircle className="w-4 h-4 shrink-0 text-red-400" />
          <span>{error}</span>
        </div>
      )}

      {/* Image Preview Grid */}
      {images.length > 0 && (
        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs text-[#DCC5A3]/80">
            <span>Selected Images ({images.length}/{maxImages})</span>
            <button
              type="button"
              onClick={() => onChange([])}
              className="text-[#E9C68A] hover:underline"
              disabled={disabled}
            >
              Clear All
            </button>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-3">
            {images.map((file, idx) => {
              const previewUrl = previewMap.get(file);
              const fileSizeKB = (file.size / 1024).toFixed(0);

              return (
                <div
                  key={`${file.name}-${file.size}-${file.lastModified}-${idx}`}
                  className="relative group rounded-xl overflow-hidden bg-[#24151D] border border-[#A77A67]/40 aspect-square flex flex-col"
                >
                  {previewUrl && (
                    <img
                      src={previewUrl}
                      alt={file.name}
                      className="w-full h-full object-cover"
                    />
                  )}

                  {/* Primary Badge */}
                  {idx === 0 && (
                    <span className="absolute top-1.5 left-1.5 bg-[#E9C68A] text-[#24151D] text-[9px] font-bold px-1.5 py-0.5 rounded shadow">
                      Primary
                    </span>
                  )}

                  {/* Remove Button */}
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      handleRemove(idx);
                    }}
                    disabled={disabled}
                    className="absolute top-1.5 right-1.5 w-6 h-6 rounded-full bg-black/70 hover:bg-red-600 text-white flex items-center justify-center transition-colors shadow"
                    title="Remove image"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>

                  {/* File info footer */}
                  <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/90 via-black/50 to-transparent p-1.5 text-[10px] text-white truncate">
                    <p className="truncate font-medium">{file.name}</p>
                    <p className="text-[#DCC5A3]/70">{fileSizeKB} KB</p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
