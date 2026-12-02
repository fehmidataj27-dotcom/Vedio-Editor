import React, { useRef, useState, useEffect } from 'react';
import { Play, Pause, RotateCcw, Volume2, Maximize, ZoomIn, Scissors, Trash2 } from 'lucide-react';
import { Scene, TimelineClip } from '../types';

interface TimelineEditorProps {
  scenes: Scene[];
  clips: TimelineClip[];
  currentTime: number;
  duration: number;
  onSeek: (time: number) => void;
  onSplitClip: (clipIndex: number, splitTime: number) => void;
  onDeleteClip: (clipIndex: number) => void;
}

export const TimelineEditor: React.FC<TimelineEditorProps> = ({
  scenes,
  clips,
  currentTime,
  duration,
  onSeek,
  onSplitClip,
  onDeleteClip
}) => {
  const timelineRef = useRef<HTMLDivElement>(null);
  const [selectedClip, setSelectedClip] = useState<number | null>(null);

  const handleTimelineClick = (e: React.MouseEvent) => {
    if (!timelineRef.current || duration === 0) return;
    const rect = timelineRef.current.getBoundingClientRect();
    const clickX = e.clientX - rect.left;
    const progress = Math.max(0, Math.min(1, clickX / rect.width));
    onSeek(progress * duration);
  };

  const playheadPercent = duration > 0 ? (currentTime / duration) * 100 : 0;

  return (
    <div className="h-64 bg-studio-panel border-t border-studio-border flex flex-col select-none">
      {/* Timeline Controls & Tools */}
      <div className="h-10 px-4 bg-studio-surface/60 border-b border-studio-border flex justify-between items-center text-xs">
        <div className="flex items-center space-x-3">
          <button
            onClick={() => selectedClip !== null && onSplitClip(selectedClip, currentTime)}
            className="flex items-center space-x-1.5 px-2.5 py-1 bg-studio-card hover:bg-studio-border rounded text-gray-300 hover:text-white transition"
            title="Split Clip at Playhead (S)"
          >
            <Scissors className="w-3.5 h-3.5" />
            <span>Split (S)</span>
          </button>
          <button
            onClick={() => selectedClip !== null && onDeleteClip(selectedClip)}
            className="flex items-center space-x-1.5 px-2.5 py-1 bg-studio-card hover:bg-red-950/40 text-red-400 hover:text-red-300 rounded transition"
            title="Delete Selected Clip (Del)"
          >
            <Trash2 className="w-3.5 h-3.5" />
            <span>Delete</span>
          </button>
        </div>

        <div className="font-mono text-indigo-400 font-bold tracking-wider">
          {currentTime.toFixed(2)}s / {duration.toFixed(2)}s
        </div>

        <div className="flex items-center space-x-2 text-gray-400">
          <span className="text-[11px]">Timeline Track View</span>
        </div>
      </div>

      {/* Tracks Container */}
      <div
        ref={timelineRef}
        onClick={handleTimelineClick}
        className="flex-1 relative bg-studio-bg overflow-x-auto overflow-y-hidden p-3 flex flex-col justify-center space-y-2 cursor-pointer"
      >
        {/* Playhead Indicator */}
        <div
          className="absolute top-0 bottom-0 w-0.5 bg-red-500 z-30 pointer-events-none"
          style={{ left: `${playheadPercent}%` }}
        >
          <div className="w-3 h-3 bg-red-500 transform -translate-x-[5px] rotate-45" />
        </div>

        {/* Video Track 1 */}
        <div className="h-12 bg-studio-surface/80 rounded-lg border border-studio-border/60 relative flex overflow-hidden">
          {scenes.map((sc, i) => {
            const widthPct = duration > 0 ? (sc.duration / duration) * 100 : 100 / (scenes.length || 1);
            return (
              <div
                key={sc.id || i}
                onClick={(e) => {
                  e.stopPropagation();
                  setSelectedClip(i);
                }}
                className={`h-full border-r border-studio-panel relative flex items-center px-2 text-[10px] truncate transition ${
                  selectedClip === i
                    ? 'bg-indigo-600/60 border-2 border-indigo-400'
                    : 'bg-indigo-950/40 hover:bg-indigo-900/40 text-gray-300'
                }`}
                style={{ width: `${widthPct}%` }}
              >
                <div className="font-mono font-bold text-indigo-300 mr-1.5">S{i + 1}</div>
                <span className="truncate">{sc.text}</span>
                <span className="ml-auto text-[9px] font-mono text-gray-400">{sc.duration.toFixed(1)}s</span>
              </div>
            );
          })}
        </div>

        {/* Audio / Voiceover Track */}
        <div className="h-8 bg-studio-surface/50 rounded-lg border border-studio-border/40 relative flex items-center px-2">
          {scenes.map((sc, i) => {
            const widthPct = duration > 0 ? (sc.duration / duration) * 100 : 100 / (scenes.length || 1);
            return (
              <div
                key={`audio-${i}`}
                className="h-5 bg-emerald-950/50 border border-emerald-600/30 rounded px-1.5 flex items-center text-[9px] text-emerald-400 font-mono mr-1"
                style={{ width: `${widthPct}%` }}
              >
                <Volume2 className="w-3 h-3 mr-1 flex-shrink-0" />
                <span className="truncate">Voice S{i + 1}</span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};
