import React, { useState } from 'react';
import { Search, Sparkles, Filter, Plus, ExternalLink, Play } from 'lucide-react';
import { StockItem } from '../types';
import { api } from '../services/api';

interface StockBrowserProps {
  onSelectMedia: (item: StockItem) => void;
}

export const StockBrowser: React.FC<StockBrowserProps> = ({ onSelectMedia }) => {
  const [query, setQuery] = useState('ocean');
  const [source, setSource] = useState<'pexels' | 'pixabay' | 'youtube'>('pexels');
  const [mediaType, setMediaType] = useState<'videos' | 'photos'>('videos');
  const [results, setResults] = useState<StockItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [hoveredVideo, setHoveredVideo] = useState<string | null>(null);

  const handleSearch = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    try {
      const res = await api.post('/stock/search', {
        query,
        source,
        media_type: mediaType,
      });
      setResults(res.data.results || []);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-full bg-studio-panel border-r border-studio-border">
      {/* Search Header */}
      <div className="p-4 border-b border-studio-border space-y-3">
        <div className="flex items-center space-x-2">
          {(['pexels', 'pixabay', 'youtube'] as const).map((s) => (
            <button
              key={s}
              onClick={() => { setSource(s); }}
              className={`px-3 py-1 text-xs font-semibold rounded capitalize transition ${
                source === s
                  ? 'bg-indigo-600 text-white'
                  : 'bg-studio-surface text-gray-400 hover:text-white'
              }`}
            >
              {s === 'youtube' ? 'YouTube CC' : s}
            </button>
          ))}
        </div>

        <form onSubmit={handleSearch} className="flex gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-2.5 w-4 h-4 text-gray-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search stock footage..."
              className="w-full bg-studio-surface border border-studio-border rounded-lg pl-9 pr-3 py-1.5 text-xs text-white focus:outline-none focus:border-indigo-500"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium rounded-lg transition"
          >
            {loading ? '...' : 'Search'}
          </button>
        </form>

        <div className="flex justify-between items-center text-xs text-gray-400">
          <div className="flex space-x-2">
            <button
              onClick={() => setMediaType('videos')}
              className={`px-2 py-0.5 rounded ${mediaType === 'videos' ? 'bg-studio-card text-white' : ''}`}
            >
              Videos
            </button>
            <button
              onClick={() => setMediaType('photos')}
              className={`px-2 py-0.5 rounded ${mediaType === 'photos' ? 'bg-studio-card text-white' : ''}`}
            >
              Photos
            </button>
          </div>
          <span className="text-[10px] text-gray-500">Royalty-Free Sources</span>
        </div>
      </div>

      {/* Media Results Grid */}
      <div className="flex-1 overflow-y-auto p-3 grid grid-cols-2 gap-3 content-start">
        {results.map((item) => (
          <div
            key={item.id}
            onMouseEnter={() => setHoveredVideo(item.id)}
            onMouseLeave={() => setHoveredVideo(null)}
            className="group relative bg-studio-surface border border-studio-border rounded-lg overflow-hidden flex flex-col cursor-pointer hover:border-indigo-500 transition shadow-sm"
          >
            <div className="relative aspect-video w-full bg-black overflow-hidden">
              {hoveredVideo === item.id && item.media_type === 'video' ? (
                <video
                  src={item.preview_url}
                  autoPlay
                  loop
                  muted
                  playsInline
                  className="w-full h-full object-cover"
                />
              ) : (
                <img
                  src={item.thumbnail}
                  alt={item.title}
                  className="w-full h-full object-cover group-hover:scale-105 transition duration-300"
                />
              )}
              <span className="absolute top-1.5 left-1.5 px-1.5 py-0.5 bg-black/70 backdrop-blur-xs text-[10px] text-white rounded font-mono uppercase">
                {item.source}
              </span>
              {item.media_type === 'video' && (
                <span className="absolute bottom-1.5 right-1.5 px-1 py-0.5 bg-black/70 text-[10px] text-white rounded">
                  {Math.round(item.duration)}s
                </span>
              )}
            </div>

            <div className="p-2 flex flex-col justify-between flex-1">
              <p className="text-[11px] text-gray-300 line-clamp-1 font-medium">{item.title}</p>
              <div className="flex justify-between items-center mt-2 pt-1 border-t border-studio-border/50">
                <span className="text-[10px] text-gray-500">{item.width}x{item.height}</span>
                <button
                  onClick={() => onSelectMedia(item)}
                  className="flex items-center space-x-1 px-2 py-0.5 bg-indigo-600 hover:bg-indigo-500 text-white rounded text-[10px] transition"
                >
                  <Plus className="w-3 h-3" />
                  <span>Add Clip</span>
                </button>
              </div>
            </div>
          </div>
        ))}

        {results.length === 0 && !loading && (
          <div className="col-span-2 text-center py-10 text-gray-500 text-xs">
            No clips found. Type a keyword above (e.g. "ocean", "nature", "city") and hit Search.
          </div>
        )}
      </div>
    </div>
  );
};
