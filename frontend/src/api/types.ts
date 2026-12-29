export interface StoreInfo {
  id: number;
  slug: string;
  name: string;
  tagline: string;
  welcome_title: string;
  welcome_subtitle: string;
  accent_color: string;
  logo_url: string | null;
  idle_timeout_seconds: number;
  show_prices: boolean;
  currency: string;
}

export interface ProviderInfo {
  name: string;
  label: string;
  available: boolean;
  reason: string;
}

export interface KioskConfig {
  store: StoreInfo;
  provider: ProviderInfo;
  session_ttl_minutes: number;
  share_ttl_hours: number;
  max_upload_mb: number;
}

export type TryOnClass = 'upper_body' | 'lower_body' | 'dresses';

export interface Category {
  id: number;
  slug: string;
  name: string;
  tryon_class: TryOnClass;
  description: string;
  sort_order: number;
  active: boolean;
  garment_count?: number;
}

export interface Variant {
  id: number;
  name: string;
  color_hex: string;
  image_url: string;
  width: number;
  height: number;
  sort_order: number;
}

export interface Fabric {
  id: number;
  name: string;
  kind: 'fabric' | 'pattern';
  material: string;
  description: string;
  image_url: string;
  dominant_hex: string;
  tile_scale: number;
  active: boolean;
  is_sample: boolean;
}

export interface Garment {
  id: number;
  category_id: number;
  name: string;
  description: string;
  sku: string;
  price: string;
  collection: string;
  details: Record<string, string>;
  sort_order: number;
  active: boolean;
  is_sample: boolean;
  variants: Variant[];
  fabric_ids: number[];
}

export interface Catalog {
  categories: Category[];
  garments: Garment[];
  fabrics: Fabric[];
}

export type JobStatus = 'queued' | 'preparing' | 'generating' | 'finishing' | 'succeeded' | 'failed' | 'cancelled';

export interface Job {
  id: string;
  status: JobStatus;
  stage_message: string;
  error: string | null;
  retryable: boolean | null;
  garment_id: number | null;
  variant_id: number | null;
  fabric_id: number | null;
  garment_name: string;
  provider: string;
  attempts: number;
  saved: boolean;
  queue_position: number;
  typical_seconds: number | null;
  created_at: string | null;
  started_at: string | null;
  finished_at: string | null;
  meta: Record<string, unknown>;
  has_result: boolean;
}

export interface SessionInfo {
  session_id: string;
  token: string;
  expires_at: string;
}

export interface PhotoInfo {
  width: number;
  height: number;
  warnings: string[];
}

export interface ShareInfo {
  share_id: string;
  url: string;
  qr_svg: string;
  expires_at: string;
  warning: string | null;
}
