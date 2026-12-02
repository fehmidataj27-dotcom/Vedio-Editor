import React, { useState } from 'react';
import { Sparkles, Layers, Sliders, Volume2, Wand2, ArrowRight } from 'lucide-react';
import { api } from '../services/api';

interface NewProjectModalProps {
  isOpen: boolean;
  onClose: () => void;
  onProjectCreated: (project: any) => void;
}

export const NewProjectModal: React.FC<NewProjectModalProps> = ({ isOpen, onClose, onProjectCreated }) => {
  const [name, setName] = useState('Epic Tech Revolution');
  const [script, setScript] = useState(
    'Artificial intelligence is completely redefining the frontier of human creativity. ' +
    'From intelligent algorithms to majestic digital art, possibilities are endless. ' +
    'Creators now harness machine learning to craft breathtaking cinematic realities. ' +
    'The horizon of modern cinema has transformed forever. ' +
    'Step boldly into the new dawn of autonomous production.'
  );
  const [aspectRatio, setAspectRatio] = useState('16:9');
  const [mediaType, setMediaType] = useState('mixed');
  const [workingMode, setWorkingMode] = useState('auto');
  const [voice, setVoice] = useState('en-US-ChristopherNeural');
  const [captionStyle, setCaptionStyle] = useState('tiktok_highlight');
  const [music, setMusic] = useState('lofi_ambient');
  const [colorGrade, setColorGrade] = useState('cinematic');
  const [loading, setLoading] = useState(false);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await api.post('/projects', {
        name,
        script,
        aspect_ratio: aspectRatio,
        media_type: mediaType,
        working_mode: workingMode,
        voice,
        caption_style: captionStyle,
        music,
        color_grade: colorGrade,
      });
      onProjectCreated(res.data);
      onClose();
    } catch (err) {
      console.error(err);
      alert('Error creating project');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
      <div className="bg-studio-panel border border-studio-border rounded-xl w-full max-w-3xl overflow-hidden shadow-2xl flex flex-col max-h-[90vh]">
        {/* Header */}
        <div className="px-6 py-4 border-b border-studio-border flex justify-between items-center bg-studio-surface/50">
          <div className="flex items-center space-x-2">
            <Sparkles className="w-5 h-5 text-indigo-400" />
            <h2 className="text-lg font-bold text-white tracking-wide">Create New Studio Project</h2>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-white transition">✕</button>
        </div>

        {/* Content Form */}
        <form onSubmit={handleSubmit} className="p-6 overflow-y-auto space-y-5 flex-1">
          <div>
            <label className="block text-xs font-semibold text-gray-400 uppercase tracking-wider mb-1">Project Name</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full bg-studio-surface border border-studio-border rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-indigo-500"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-gray-400 uppercase tracking-wider mb-1">
              Script (Paste your sentences or narrative)
            </label>
            <textarea
              value={script}
              onChange={(e) => setScript(e.target.value)}
              rows={4}
              className="w-full bg-studio-surface border border-studio-border rounded-lg p-3 text-white text-sm focus:outline-none focus:border-indigo-500 resize-none font-mono"
              placeholder="Paste your script here..."
              required
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase tracking-wider mb-1">Aspect Ratio</label>
              <select
                value={aspectRatio}
                onChange={(e) => setAspectRatio(e.target.value)}
                className="w-full bg-studio-surface border border-studio-border rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-indigo-500"
              >
                <option value="16:9">16:9 Landscape (YouTube, Desktop)</option>
                <option value="9:16">9:16 Vertical (TikTok, Reels, Shorts)</option>
                <option value="1:1">1:1 Square (Instagram)</option>
                <option value="4:5">4:5 Portrait</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase tracking-wider mb-1">Visual Generation Style</label>
              <select
                value={mediaType}
                onChange={(e) => setMediaType(e.target.value)}
                className="w-full bg-studio-surface border border-studio-border rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-indigo-500"
              >
                <option value="mixed">Dynamic Mixed (Stock + YouTube + Library)</option>
                <option value="youtube">Real YouTube CC Videos (Dynamic Footage)</option>
                <option value="ai">AI Generative Art (Midjourney/Pollinations Style)</option>
                <option value="photos">Cinematic Photos (Ken Burns Pan/Zoom)</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase tracking-wider mb-1">Working Mode</label>
              <select
                value={workingMode}
                onChange={(e) => setWorkingMode(e.target.value)}
                className="w-full bg-studio-surface border border-studio-border rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-indigo-500"
              >
                <option value="auto">Auto Pipeline (Hands-off)</option>
                <option value="manual">Manual Stock Editing</option>
                <option value="ai">AI Generative Mode</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase tracking-wider mb-1">Color Grading</label>
              <select
                value={colorGrade}
                onChange={(e) => setColorGrade(e.target.value)}
                className="w-full bg-studio-surface border border-studio-border rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-indigo-500"
              >
                <option value="cinematic">Cinematic</option>
                <option value="vivid">Vivid & High Contrast</option>
                <option value="warm">Golden Warm</option>
                <option value="cool">Teal / Cool</option>
                <option value="none">Natural / Flat</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase tracking-wider mb-1">Caption Style</label>
              <select
                value={captionStyle}
                onChange={(e) => setCaptionStyle(e.target.value)}
                className="w-full bg-studio-surface border border-studio-border rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-indigo-500"
              >
                <option value="tiktok_highlight">TikTok Yellow Outline</option>
                <option value="bold_yellow">Bold High-Impact Yellow</option>
                <option value="minimal">Minimal White</option>
                <option value="none">No Subtitles</option>
              </select>
            </div>
          </div>

          <div className="bg-indigo-950/30 border border-indigo-800/40 rounded-lg p-3 text-xs text-indigo-300">
            <strong>AutoCut Guarantee:</strong> Free to run with automated fallback models. ElevenLabs, Gemini, and Pexels/Pixabay API keys can be entered anytime in Settings for elevated studio fidelity.
          </div>

          <div className="flex justify-end space-x-3 pt-3 border-t border-studio-border">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-sm text-gray-400 hover:text-white transition"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="flex items-center space-x-2 bg-indigo-600 hover:bg-indigo-500 text-white px-5 py-2 rounded-lg font-medium text-sm transition shadow-lg shadow-indigo-600/30 disabled:opacity-50"
            >
              <span>{loading ? 'Creating...' : 'Initialize Project'}</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
