export interface Scene {
  id: string;
  index: number;
  text: string;
  keywords: string[];
  mood: string;
  visual_description: string;
  media_type: 'video' | 'photo' | 'ai';
  source: string;
  media_url?: string;
  thumbnail?: string;
  local_media_path?: string;
  visual_id?: string;
  audio_path?: string;
  duration: number;
  audio_duration: number;
  sync_status: 'matched' | 'gap' | 'mismatch';
  attribution?: string;
}

export interface TimelineClip {
  id: string;
  scene_id?: string;
  media_path: string;
  media_type: 'video' | 'photo';
  start_time: number;
  end_time: number;
  timeline_in: number;
  timeline_out: number;
  speed: number;
  volume: number;
  transition: string;
  attribution?: string;
}

export interface Project {
  id: string;
  name: string;
  aspect_ratio: '16:9' | '9:16' | '1:1' | '4:5';
  media_type: 'videos' | 'photos' | 'mixed';
  working_mode: 'auto' | 'manual' | 'ai';
  voice: string;
  caption_style: string;
  music: string;
  transition_style: string;
  color_grade: string;
  script: string;
  scenes: Scene[];
  timeline: TimelineClip[];
}

export interface StockItem {
  id: string;
  source: 'pexels' | 'pixabay' | 'youtube';
  media_type: 'video' | 'photo';
  title: string;
  thumbnail: string;
  preview_url: string;
  download_url: string;
  width: number;
  height: number;
  duration: number;
  attribution: string;
}

export interface VoiceItem {
  voice_id: string;
  name: string;
  gender: string;
  accent: string;
  preview_url?: string;
  category: string;
}

export interface DocumentaryBox {
  id: string;
  kind: 'person' | 'date' | 'place' | 'role';
  title: string;
  subtitle?: string;
  start: number;
  duration: number;
  is_rtl?: boolean;
}

export interface DocumentarySettings {
  frame_style: 'vintage_print' | 'thin_white' | 'old_paper' | 'polaroid' | 'torn_paper' | 'thin_outline';
  photo_animation: 'subtle' | 'medium' | 'dynamic';
  film_grain: boolean;
  vignette: boolean;
  light_leak: boolean;
  colorize: boolean;
  box_color: string;
  box_text_color: string;
  font_family: string;
  typing_speed: number;
  typing_sound: boolean;
  box_density: 'low' | 'medium' | 'high';
  box_placement: 'lower_third' | 'beside_photo';
}
