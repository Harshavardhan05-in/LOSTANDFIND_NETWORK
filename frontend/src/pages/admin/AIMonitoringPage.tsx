import React from 'react';
import { Sparkles, Cpu, Activity, Zap, CheckCircle2, Sliders, Database } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';

export const AIMonitoringPage: React.FC = () => {
  return (
    <div className="space-y-8 text-left">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Multimodal Neural Architecture
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            AI Engine Telemetry & Weights
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Real-time inference latencies, CLIP embedding dimensions, cosine similarity calibration, and vector cache stats.
          </p>
        </div>

        <Badge variant="forest" className="text-xs py-1.5 px-3">
          MODELS ONLINE (GPU CUDA ACCELERATED)
        </Badge>
      </div>

      {/* 4 Coloured Metric Weight Cards (Reference 2 Aesthetic) */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-6">
        
        {/* Card 1: Burgundy Surface */}
        <div className="rounded-2xl bg-[#512638] border-2 border-[#A77A67]/50 p-6 shadow-xl space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">CLIP Vision Embedding</span>
            <Sparkles className="w-5 h-5 text-[#E9C68A]" />
          </div>
          <h3 className="text-4xl font-serif font-black text-[#F4EAD8]">40%</h3>
          <p className="text-xs text-[#DCC5A3]/70">ViT-B/32 image vector cosine distance</p>
        </div>

        {/* Card 2: Plum Surface */}
        <div className="rounded-2xl bg-[#302333] border-2 border-[#9C5263]/60 p-6 shadow-xl space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">NLP Semantic Similarity</span>
            <Cpu className="w-5 h-5 text-[#E9C68A]" />
          </div>
          <h3 className="text-4xl font-serif font-black text-[#E9C68A]">30%</h3>
          <p className="text-xs text-[#DCC5A3]/70">Sentence-Transformers MiniLM text match</p>
        </div>

        {/* Card 3: Deep Forest Surface */}
        <div className="rounded-2xl bg-[#29443B] border-2 border-[#E9C68A]/40 p-6 shadow-xl space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">Geospatial Proximity</span>
            <Zap className="w-5 h-5 text-[#E9C68A]" />
          </div>
          <h3 className="text-4xl font-serif font-black text-[#E9C68A]">15%</h3>
          <p className="text-xs text-[#DCC5A3]/70">Corridor distance & district bounds</p>
        </div>

        {/* Card 4: Deep Wine Surface */}
        <div className="rounded-2xl bg-[#351C2B] border-2 border-[#A77A67]/50 p-6 shadow-xl space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">Temporal Decay</span>
            <Activity className="w-5 h-5 text-[#E9C68A]" />
          </div>
          <h3 className="text-4xl font-serif font-black text-[#F4EAD8]">15%</h3>
          <p className="text-xs text-[#DCC5A3]/70">Time delta decay curve</p>
        </div>

      </div>

      {/* Model Nodes & Health */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        
        <div className="rounded-3xl bg-[#512638] border-2 border-[#A77A67]/40 p-6 sm:p-8 shadow-2xl space-y-5">
          <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Inference Performance Benchmarks</h3>
          
          <div className="space-y-4 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-[#DCC5A3]/80">Image Vectorization Latency</span>
              <span className="font-mono font-bold text-[#E9C68A]">124 ms</span>
            </div>
            <div className="w-full bg-[#24151D] h-2 rounded-full overflow-hidden">
              <div className="bg-[#E9C68A] h-full w-[24%]" />
            </div>

            <div className="flex items-center justify-between pt-2">
              <span className="text-[#DCC5A3]/80">Text Semantic Encoding Latency</span>
              <span className="font-mono font-bold text-[#E9C68A]">48 ms</span>
            </div>
            <div className="w-full bg-[#24151D] h-2 rounded-full overflow-hidden">
              <div className="bg-[#E9C68A] h-full w-[12%]" />
            </div>

            <div className="flex items-center justify-between pt-2">
              <span className="text-[#DCC5A3]/80">Cross-Correlation Scan (1,000 Opposite Items)</span>
              <span className="font-mono font-bold text-[#E9C68A]">18 ms</span>
            </div>
            <div className="w-full bg-[#24151D] h-2 rounded-full overflow-hidden">
              <div className="bg-[#E9C68A] h-full w-[8%]" />
            </div>
          </div>
        </div>

        <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 sm:p-8 shadow-2xl space-y-5">
          <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Vector Index Inventory</h3>
          
          <div className="space-y-3">
            <div className="p-3.5 rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/30 flex items-center justify-between text-xs">
              <div>
                <p className="font-semibold text-[#F4EAD8]">Indexed Image Embeddings</p>
                <p className="text-[10px] text-[#DCC5A3]/60">512-dim normalized vectors</p>
              </div>
              <span className="font-mono font-bold text-sm text-[#E9C68A]">684 Vectors</span>
            </div>

            <div className="p-3.5 rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/30 flex items-center justify-between text-xs">
              <div>
                <p className="font-semibold text-[#F4EAD8]">Candidate Correlation Cache</p>
                <p className="text-[10px] text-[#DCC5A3]/60">HNSW graph index on Redis</p>
              </div>
              <Badge variant="forest" className="text-[10px]">SYNCED</Badge>
            </div>

            <div className="p-3.5 rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/30 flex items-center justify-between text-xs">
              <div>
                <p className="font-semibold text-[#F4EAD8]">Minimum Match Threshold</p>
                <p className="text-[10px] text-[#DCC5A3]/60">Triggers officer alert</p>
              </div>
              <span className="font-mono font-bold text-sm text-[#F4EAD8]">60.0%</span>
            </div>
          </div>
        </div>

      </div>

    </div>
  );
};