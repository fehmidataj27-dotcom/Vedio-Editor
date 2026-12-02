import React, { useState, useEffect } from 'react';
import { Key, Save, CheckCircle, Folder, Cpu, HelpCircle } from 'lucide-react';
import { api } from '../services/api';

export const SettingsView: React.FC = () => {
  const [keys, setKeys] = useState({
    GEMINI_API_KEY: '',
    ELEVENLABS_API_KEY: '',
    PEXELS_API_KEY: '',
    PIXABAY_API_KEY: '',
    YOUTUBE_API_KEY: '',
    FAL_KEY: '',
    DEFAULT_CLIP_DURATION: 2.0,
    USE_GPU: false,
    AI_IMAGE_PROVIDER: 'pollinations',
    AI_VIDEO_PROVIDER: 'seedance',
  });
  const [saved, setSaved] = useState(false);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetchSettings();
  }, []);

  const fetchSettings = async () => {
    try {
      const res = await api.get('/settings');
      // Set configuration values
      setKeys((prev) => ({
        ...prev,
        DEFAULT_CLIP_DURATION: res.data.DEFAULT_CLIP_DURATION || 2.0,
        USE_GPU: res.data.USE_GPU || false,
        AI_IMAGE_PROVIDER: res.data.AI_IMAGE_PROVIDER || 'pollinations',
        AI_VIDEO_PROVIDER: res.data.AI_VIDEO_PROVIDER || 'seedance',
      }));
    } catch (e) {
      console.error(e);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await api.post('/settings', keys);
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch (e) {
      console.error(e);
      alert('Error saving settings');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex-1 bg-studio-bg p-8 overflow-y-auto">
      <div className="max-w-3xl mx-auto space-y-6">
        <div>
          <h2 className="text-xl font-bold text-white tracking-wide">Studio Configuration & API Keys</h2>
          <p className="text-xs text-gray-400 mt-1">
            Keys are securely stored in local <code className="bg-studio-surface px-1.5 py-0.5 rounded text-indigo-300">.env</code> and never transmitted outside your machine.
          </p>
        </div>

        <form onSubmit={handleSave} className="space-y-6">
          {/* API Keys Section */}
          <div className="bg-studio-panel border border-studio-border rounded-xl p-6 space-y-4 shadow-lg">
            <h3 className="text-sm font-bold text-white flex items-center space-x-2">
              <Key className="w-4 h-4 text-indigo-400" />
              <span>Provider Credentials (Free & Premium)</span>
            </h3>

            <div className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-gray-300 mb-1">
                  Google Gemini API Key (Script Analyzer & Prompt Expander)
                </label>
                <input
                  type="password"
                  value={keys.GEMINI_API_KEY}
                  onChange={(e) => setKeys({ ...keys, GEMINI_API_KEY: e.target.value })}
                  placeholder="Free at aistudio.google.com"
                  className="w-full bg-studio-surface border border-studio-border rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500 font-mono"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-300 mb-1">
                  ElevenLabs API Key (Ultra-realistic Voiceover TTS)
                </label>
                <input
                  type="password"
                  value={keys.ELEVENLABS_API_KEY}
                  onChange={(e) => setKeys({ ...keys, ELEVENLABS_API_KEY: e.target.value })}
                  placeholder="xi-api-key from elevenlabs.io"
                  className="w-full bg-studio-surface border border-studio-border rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500 font-mono"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-300 mb-1">
                    Pexels API Key (Free 4K Stock Footage)
                  </label>
                  <input
                    type="password"
                    value={keys.PEXELS_API_KEY}
                    onChange={(e) => setKeys({ ...keys, PEXELS_API_KEY: e.target.value })}
                    placeholder="Free at pexels.com/api"
                    className="w-full bg-studio-surface border border-studio-border rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500 font-mono"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-gray-300 mb-1">
                    Pixabay API Key (Stock Media)
                  </label>
                  <input
                    type="password"
                    value={keys.PIXABAY_API_KEY}
                    onChange={(e) => setKeys({ ...keys, PIXABAY_API_KEY: e.target.value })}
                    placeholder="Free at pixabay.com/api/docs"
                    className="w-full bg-studio-surface border border-studio-border rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500 font-mono"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-300 mb-1">
                    YouTube Data API v3 Key
                  </label>
                  <input
                    type="password"
                    value={keys.YOUTUBE_API_KEY}
                    onChange={(e) => setKeys({ ...keys, YOUTUBE_API_KEY: e.target.value })}
                    placeholder="Google Cloud Console Key"
                    className="w-full bg-studio-surface border border-studio-border rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500 font-mono"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-gray-300 mb-1">
                    fal.ai / Seedance Key (AI Video)
                  </label>
                  <input
                    type="password"
                    value={keys.FAL_KEY}
                    onChange={(e) => setKeys({ ...keys, FAL_KEY: e.target.value })}
                    placeholder="fal.ai API key"
                    className="w-full bg-studio-surface border border-studio-border rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500 font-mono"
                  />
                </div>
              </div>
            </div>
          </div>

          {/* Engine Settings */}
          <div className="bg-studio-panel border border-studio-border rounded-xl p-6 space-y-4 shadow-lg">
            <h3 className="text-sm font-bold text-white flex items-center space-x-2">
              <Cpu className="w-4 h-4 text-indigo-400" />
              <span>Editing & Processing Defaults</span>
            </h3>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-gray-300 mb-1">Default Clip Cut Duration (s)</label>
                <input
                  type="number"
                  step="0.5"
                  min="1"
                  max="10"
                  value={keys.DEFAULT_CLIP_DURATION}
                  onChange={(e) => setKeys({ ...keys, DEFAULT_CLIP_DURATION: parseFloat(e.target.value) })}
                  className="w-full bg-studio-surface border border-studio-border rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-300 mb-1">Free AI Image Provider</label>
                <select
                  value={keys.AI_IMAGE_PROVIDER}
                  onChange={(e) => setKeys({ ...keys, AI_IMAGE_PROVIDER: e.target.value })}
                  className="w-full bg-studio-surface border border-studio-border rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
                >
                  <option value="pollinations">Pollinations.ai (Free, Zero Key)</option>
                  <option value="gemini">Gemini Image (Free Tier)</option>
                  <option value="huggingface">Hugging Face Inference</option>
                </select>
              </div>
            </div>
          </div>

          {/* Legal Responsibility Notice */}
          <div className="bg-amber-950/20 border border-amber-800/40 rounded-xl p-4 text-xs text-amber-300 flex items-start space-x-3">
            <HelpCircle className="w-5 h-5 flex-shrink-0 text-amber-400 mt-0.5" />
            <div>
              <strong className="block text-amber-200">Legal & Terms of Service Notice</strong>
              The user is entirely responsible for ensuring compliance with copyright, licensing terms, and platform terms of service for any media downloaded or generated via AutoCut Studio. Creative Commons and royalty-free sources are prioritized by default.
            </div>
          </div>

          <div className="flex items-center justify-between pt-2">
            {saved && (
              <span className="flex items-center space-x-1.5 text-xs text-emerald-400">
                <CheckCircle className="w-4 h-4" />
                <span>Settings saved successfully!</span>
              </span>
            )}
            <div className="ml-auto">
              <button
                type="submit"
                disabled={loading}
                className="flex items-center space-x-2 px-6 py-2.5 bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg text-xs font-bold transition shadow-lg shadow-indigo-600/30"
              >
                <Save className="w-4 h-4" />
                <span>{loading ? 'Saving...' : 'Save Configuration'}</span>
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
};
