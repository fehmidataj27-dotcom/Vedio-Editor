import React, { useRef, useState, useEffect } from 'react';
import { Play, Pause, RotateCcw, Volume2, Maximize, AlertCircle } from 'lucide-react';

interface PreviewPlayerProps {
  videoUrl?: string;
  aspectRatio: string;
  isPlaying: boolean;
  onTogglePlay: () => void;
  currentTime: number;
  onTimeUpdate: (time: number) => void;
  onDurationChange: (duration: number) => void;
}

export const PreviewPlayer: React.FC<PreviewPlayerProps> = ({
  videoUrl,
  aspectRatio,
  isPlaying,
  onTogglePlay,
  currentTime,
  onTimeUpdate,
  onDurationChange,
}) => {
  const videoRef = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    if (videoRef.current && videoUrl) {
      videoRef.current.load();
    }
  }, [videoUrl]);

  useEffect(() => {
    if (videoRef.current) {
      if (isPlaying) {
        videoRef.current.play().catch((err) => {
          console.warn("Autoplay blocked or waiting user gesture:", err);
        });
      } else {
        videoRef.current.pause();
      }
    }
  }, [isPlaying]);

  useEffect(() => {
    if (videoRef.current && Math.abs(videoRef.current.currentTime - currentTime) > 0.3) {
      videoRef.current.currentTime = currentTime;
    }
  }, [currentTime]);

  const getAspectClass = () => {
    if (aspectRatio === '9:16') return 'aspect-[9/16] max-h-[85%]';
    if (aspectRatio === '1:1') return 'aspect-square max-h-[85%]';
    if (aspectRatio === '4:5') return 'aspect-[4/5] max-h-[85%]';
    return 'aspect-video max-w-[90%]';
  };

  return (
    <div className="flex-1 bg-black flex flex-col items-center justify-center relative overflow-hidden p-4">
      {/* Viewport Canvas */}
      <div className={`relative bg-studio-surface border border-studio-border/60 rounded-xl overflow-hidden shadow-2xl flex items-center justify-center ${getAspectClass()}`}>
        {videoUrl ? (
          <video
            ref={videoRef}
            src={videoUrl}
            controls
            playsInline
            preload="auto"
            onPlay={() => {}}
            onPause={() => {}}
            onTimeUpdate={(e) => onTimeUpdate((e.target as HTMLVideoElement).currentTime)}
            onLoadedMetadata={(e) => onDurationChange((e.target as HTMLVideoElement).duration)}
            className="w-full h-full object-contain"
          />
        ) : (
          <div className="flex flex-col items-center justify-center p-8 text-center text-gray-500 space-y-3">
            <div className="w-12 h-12 rounded-full bg-studio-card flex items-center justify-center text-indigo-400">
              <Play className="w-6 h-6 ml-0.5" />
            </div>
            <div>
              <p className="text-sm font-semibold text-gray-300">Ready for Playback</p>
              <p className="text-xs text-gray-500 mt-1">Start Auto Generation or drop clips on the timeline</p>
            </div>
          </div>
        )}

        {/* Aspect Ratio Badge */}
        <span className="absolute top-3 left-3 px-2 py-0.5 bg-black/75 backdrop-blur-sm rounded text-[10px] font-mono text-gray-300 uppercase tracking-wider border border-white/10">
          {aspectRatio}
        </span>
      </div>

      {/* Floating Transport Bar */}
      <div className="mt-3 flex items-center space-x-4 bg-studio-panel/90 backdrop-blur-md px-5 py-2 rounded-full border border-studio-border shadow-xl">
        <button
          onClick={() => {
            if (videoRef.current) videoRef.current.currentTime = 0;
            onTimeUpdate(0);
          }}
          className="text-gray-400 hover:text-white transition"
        >
          <RotateCcw className="w-4 h-4" />
        </button>

        <button
          onClick={onTogglePlay}
          className="w-9 h-9 rounded-full bg-indigo-600 hover:bg-indigo-500 flex items-center justify-center text-white transition shadow-lg shadow-indigo-600/30"
        >
          {isPlaying ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4 ml-0.5" />}
        </button>

        <span className="text-xs font-mono text-gray-300">
          {currentTime.toFixed(1)}s
        </span>
      </div>
    </div>
  );
};
