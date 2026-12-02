import React, { useState } from 'react';
import { Sparkles, Wand2, Image, Video, RefreshCw, Plus, Check } from 'lucide-react';
import { api } from '../services/api';

interface AIStudioProps {
  onAddToTimeline: (media: any) => void;
}

export const AIStudio: React.FC<AIStudioProps> = ({ onAddToTimeline }) => {
  const [type, setType] = useState<'image' | 'video'>('image');
  const [prompt, setPrompt] = useState('Cyberpunk futuristic high-tech city street at night, neon rain reflections, ultra cinematic');
  const [negativePrompt, setNegativePrompt] = useState('blurry, deformed, distorted, low quality');
  const [style, setStyle] = useState('cinematic');
  const [aspectRatio, setAspectRatio] = useState('16:9');
  const [loading, setLoading] = useState(false);
  const [enhancing, setEnhancing] = useState(false);
  const [results, setResults] = useState<any[]>([]);

  const handleEnhance = async () => {
    if (!prompt.trim()) return;
    setEnhancing(true);
    try {
      const res = await api.post('/ai/enhance-prompt', { prompt });
      if (res.data.enhanced) {
        setPrompt(res.data.enhanced);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setEnhancing(false);
    }
  };

  const handleGenerate = async () => {
    if (!prompt.trim()) return;
    setLoading(true);
    try {
      const res = await api.post('/ai/generate', {
        type,
        prompt,
        negative_prompt: negativePrompt,
        style,
        aspect_ratio: aspectRatio,
      });
      setResults([res.data, ...results]);
    } catch (e) {
      console.error(e);
      alert('Error generating asset.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-full bg-studio-panel border-r border-studio-border p-4 space-y-4 overflow-y-auto">
      {/* Header */}
      <div className="flex justify-between items-center pb-2 border-b border-studio-border">
        <div className="flex items-center space-x-2">
          <Wand2 className="w-5 h-5 text-indigo-400" />
          <h3 className="text-sm font-bold text-white uppercase tracking-wider">AI Studio Generation</h3>
        </div>
        <div className="flex bg-studio-surface p-0.5 rounded-lg border border-studio-border text-xs">
          <button
            onClick={() => setType('image')}
            className={`flex items-center space-x-1 px-3 py-1 rounded-md font-medium transition ${
              type === 'image' ? 'bg-indigo-600 text-white' : 'text-gray-400 hover:text-white'
            }`}
          >
            <Image className="w-3.5 h-3.5" />
            <span>Image</span>
          </button>
          <button
            onClick={() => setType('video')}
            className={`flex items-center space-x-1 px-3 py-1 rounded-md font-medium transition ${
              type === 'video' ? 'bg-indigo-600 text-white' : 'text-gray-400 hover:text-white'
            }`}
          >
            <Video className="w-3.5 h-3.5" />
            <span>Video</span>
          </button>
        </div>
      </div>

      {/* Prompt Form */}
      <div className="space-y-3">
        <div>
          <div className="flex justify-between items-center mb-1">
            <label className="text-xs font-semibold text-gray-400">Prompt</label>
            <button
              onClick={handleEnhance}
              disabled={enhancing}
              className="flex items-center space-x-1 text-[11px] text-indigo-400 hover:text-indigo-300 transition"
            >
              <Sparkles className="w-3 h-3" />
              <span>{enhancing ? 'Enhancing...' : 'Enhance Prompt'}</span>
            </button>
          </div>
          <textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            rows={3}
            className="w-full bg-studio-surface border border-studio-border rounded-lg p-2.5 text-xs text-white focus:outline-none focus:border-indigo-500 font-mono"
            placeholder="Describe your scene or shot in detail..."
          />
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="text-[11px] font-semibold text-gray-400 mb-1 block">Style Preset</label>
            <select
              value={style}
              onChange={(e) => setStyle(e.target.value)}
              className="w-full bg-studio-surface border border-studio-border rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-indigo-500"
            >
              <option value="cinematic">Cinematic 35mm</option>
              <option value="realistic">Hyper-Realistic</option>
              <option value="anime">Anime / Manga</option>
              <option value="3d">3D Render Octane</option>
              <option value="documentary">National Geographic</option>
            </select>
          </div>

          <div>
            <label className="text-[11px] font-semibold text-gray-400 mb-1 block">Aspect Ratio</label>
            <select
              value={aspectRatio}
              onChange={(e) => setAspectRatio(e.target.value)}
              className="w-full bg-studio-surface border border-studio-border rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-indigo-500"
            >
              <option value="16:9">16:9 Landscape</option>
              <option value="9:16">9:16 Portrait</option>
              <option value="1:1">1:1 Square</option>
            </select>
          </div>
        </div>

        <button
          onClick={handleGenerate}
          disabled={loading}
          className="w-full py-2 bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 text-white rounded-lg text-xs font-bold transition flex items-center justify-center space-x-2 shadow-lg shadow-indigo-600/30"
        >
          {loading ? (
            <>
              <RefreshCw className="w-3.5 h-3.5 animate-spin" />
              <span>Generating with AI...</span>
            </>
          ) : (
            <>
              <Sparkles className="w-3.5 h-3.5" />
              <span>Generate {type === 'image' ? 'AI Image' : 'AI Video'}</span>
            </>
          )}
        </button>
      </div>

      {/* Results Gallery */}
      <div className="space-y-3 pt-3 border-t border-studio-border">
        <h4 className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Generated Gallery</h4>
        <div className="grid grid-cols-1 gap-3">
          {results.map((r, i) => (
            <div key={i} className="bg-studio-surface border border-studio-border rounded-lg overflow-hidden p-2 space-y-2">
              <div className="aspect-video w-full bg-black rounded overflow-hidden">
                {r.media_type === 'video' ? (
                  <video src={r.url} controls className="w-full h-full object-cover" />
                ) : (
                  <img src={r.url.startsWith('http') ? r.url : `http://127.0.0.1:8000${r.url}`} alt={r.prompt} className="w-full h-full object-cover" />
                )}
              </div>
              <p className="text-[11px] text-gray-300 font-mono line-clamp-1">{r.prompt}</p>
              <div className="flex justify-end space-x-2">
                <button
                  onClick={() => onAddToTimeline(r)}
                  className="px-2 py-1 bg-indigo-600 hover:bg-indigo-500 text-white rounded text-[10px] flex items-center space-x-1"
                >
                  <Plus className="w-3 h-3" />
                  <span>Add to Timeline</span>
                </button>
              </div>
            </div>
          ))}

          {results.length === 0 && !loading && (
            <div className="text-center py-8 text-gray-500 text-xs">
              No generations yet. Enter a prompt above and click generate.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
