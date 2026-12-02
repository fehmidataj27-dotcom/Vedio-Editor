import React from 'react';
import { Volume2, Sparkles, Wand2, RefreshCw, CheckCircle2, AlertTriangle, AlertCircle } from 'lucide-react';
import { Scene } from '../types';

interface SceneCardsProps {
  scenes: Scene[];
  onUpdateSceneText: (index: number, newText: string) => void;
  onAutoFillScene: (index: number) => void;
  onUpdateSceneMediaUrl: (index: number, mediaUrl: string) => void;
  regeneratingIndex?: number | null;
}

export const SceneCards: React.FC<SceneCardsProps> = ({
  scenes,
  onUpdateSceneText,
  onAutoFillScene,
  onUpdateSceneMediaUrl,
  regeneratingIndex,
}) => {
  return (
    <div className="flex flex-col h-full bg-studio-panel border-r border-studio-border p-3 space-y-3 overflow-y-auto">
      <div className="flex justify-between items-center pb-2 border-b border-studio-border">
        <h3 className="text-xs font-bold text-white uppercase tracking-wider">Scenes & Narration Sync</h3>
        <span className="text-[11px] text-gray-400 font-mono">{scenes.length} Scenes</span>
      </div>

      <div className="space-y-3">
        {scenes.map((scene, idx) => {
          const syncColor =
            scene.sync_status === 'matched'
              ? 'text-emerald-400 border-emerald-500/30 bg-emerald-950/20'
              : scene.sync_status === 'gap'
              ? 'text-amber-400 border-amber-500/30 bg-amber-950/20'
              : 'text-red-400 border-red-500/30 bg-red-950/20';

          return (
            <div
              key={scene.id || idx}
              className="bg-studio-surface border border-studio-border rounded-xl p-3 space-y-2.5 transition hover:border-indigo-500/50"
            >
              <div className="flex justify-between items-center text-xs">
                <div className="flex items-center space-x-2">
                  <span className="px-2 py-0.5 bg-indigo-600/30 text-indigo-400 rounded font-bold font-mono text-[10px]">
                    Scene {idx + 1}
                  </span>
                  <span className="text-[10px] text-gray-400 capitalize">{scene.mood || 'cinematic'}</span>
                </div>
                
                {/* Sync Badge */}
                <div className={`px-2 py-0.5 rounded text-[10px] font-mono border flex items-center space-x-1 ${syncColor}`}>
                  {scene.sync_status === 'matched' ? (
                    <CheckCircle2 className="w-3 h-3" />
                  ) : (
                    <AlertTriangle className="w-3 h-3" />
                  )}
                  <span>{scene.duration.toFixed(1)}s Sync</span>
                </div>
              </div>

              {/* Editable Narration Text */}
              <div>
                <textarea
                  value={scene.text}
                  onChange={(e) => onUpdateSceneText(idx, e.target.value)}
                  rows={2}
                  className="w-full bg-studio-bg border border-studio-border rounded-lg p-2 text-xs text-white focus:outline-none focus:border-indigo-500 resize-none font-sans"
                />
              </div>

              {/* Keywords Tagging */}
              <div className="flex flex-wrap gap-1">
                {scene.keywords?.map((kw, ki) => (
                  <span key={ki} className="px-1.5 py-0.5 bg-studio-card text-gray-400 rounded text-[9px] font-mono">
                    #{kw}
                  </span>
                ))}
              </div>

              {/* Scene Visual Preview & Custom Media Link */}
              <div className="bg-black/40 rounded-lg p-2 border border-studio-border/40 space-y-2">
                <div className="flex items-center justify-between text-[10px]">
                  <span className="text-gray-400 font-medium">Source: <span className="text-indigo-400 uppercase font-mono font-bold">{scene.source || 'auto'}</span></span>
                  <span className="text-gray-500 truncate max-w-[140px]">{scene.attribution || scene.visual_id || 'Matched visual'}</span>
                </div>

                <div className="flex gap-1.5">
                  <input
                    type="text"
                    placeholder="Paste YouTube or Media URL for this scene..."
                    value={scene.media_url?.startsWith('http') ? scene.media_url : ''}
                    onChange={(e) => {
                      const val = e.target.value;
                      onUpdateSceneMediaUrl(idx, val);
                    }}
                    onBlur={(e) => {
                      const val = e.target.value.trim();
                      if (val && val !== scene.media_url) {
                        onUpdateSceneMediaUrl(idx, val);
                      }
                    }}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') {
                        const target = e.target as HTMLInputElement;
                        if (target.value.trim()) {
                          onUpdateSceneMediaUrl(idx, target.value.trim());
                        }
                      }
                    }}
                    className="flex-1 bg-studio-bg border border-studio-border rounded px-2 py-1 text-[10px] text-gray-200 focus:outline-none focus:border-indigo-500 font-mono"
                  />
                  <button
                    onClick={() => onAutoFillScene(idx)}
                    disabled={regeneratingIndex === idx}
                    title="Find and regenerate new matching footage for this scene"
                    className={`px-2.5 py-1 bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 text-white shadow-md shadow-indigo-600/30 rounded text-[10px] font-semibold flex items-center space-x-1.5 transition shrink-0 active:scale-95 ${
                      regeneratingIndex === idx ? 'opacity-50 cursor-not-allowed' : ''
                    }`}
                  >
                    <RefreshCw className={`w-3 h-3 ${regeneratingIndex === idx ? 'animate-spin' : ''}`} />
                    <span>{regeneratingIndex === idx ? 'Regenerating...' : 'Regenerate Scene'}</span>
                  </button>
                </div>
              </div>
            </div>
          );
        })}

        {scenes.length === 0 && (
          <div className="text-center py-12 px-4 space-y-4">
            <p className="text-gray-400 text-xs">
              No scenes parsed yet for this script.
            </p>
            <button
              onClick={() => onAutoFillScene(-1)}
              className="px-4 py-2 bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 text-white rounded-lg text-xs font-bold transition shadow-lg shadow-indigo-600/30 flex items-center justify-center space-x-2 mx-auto"
            >
              <Sparkles className="w-4 h-4" />
              <span>Parse & Sync Scenes Now</span>
            </button>
          </div>
        )}
      </div>
    </div>
  );
};
