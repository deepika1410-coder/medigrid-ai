export type UserRole = 'Hospital Admin' | 'Pharmacy Staff' | 'Inventory Manager';

export interface HospitalInfo {
  id: number;
  name: string;
  code: string;
  city: string;
  state: string;
  address: string;
  latitude: number;
  longitude: number;
  h3_index: string;
  bed_capacity: number;
  is_demo: boolean;
}

export interface UserInfo {
  id: number;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  hospital_id: number;
  hospital: HospitalInfo;
}

export interface DemoAccount {
  email: string;
  full_name: string;
  role: UserRole;
  hospital_id: number;
  hospital_name: string;
  hospital_code: string;
}

export interface BatchItem {
  batch_id: number;
  batch_number: string;
  initial_quantity: number;
  remaining_quantity: number;
  reserved_quantity: number;
  available_quantity: number;
  date_received: string;
  expiry_date: string;
  days_remaining: number;
  expected_consumption_before_expiry: number;
  potential_expiry_surplus: number;
  expiry_risk: string;
  status: string;
}

export interface MedicineInventoryItem {
  hospital_id: number;
  hospital_name: string;
  medicine_id: number;
  medicine_name: string;
  generic_name: string;
  category: string;
  strength: string;
  dosage_form: string;
  unit: string;
  window_days: number;
  minimum_safety_stock: number;
  lead_time_days: number;
  supplier_name: string;
  physical_stock: number;
  expired_stock: number;
  reserved_stock: number;
  usable_stock: number;
  near_expiry_stock: number;
  projected_usable_stock: number;
  projected_after_lead_time: number;
  inbound_approved_qty: number;
  immediate_deficit: number;
  projected_deficit: number;
  stock_deficit: number;
  avg_daily_consumption: number;
  days_of_cover: number | null;
  predicted_stockout_date: string | null;
  shortage_risk_level: 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';
  stock_status: 'Healthy' | 'Low Stock' | 'Critical' | 'Near Expiry' | 'Expired';
  expiry_caused_shortage_risk: boolean;
  expired_unused_in_window: number;
  potential_expiry_surplus_in_window: number;
  request_priority: 'CRITICAL' | 'HIGH' | 'LOW';
  priority_reason: string;
  recommended_replenishment_qty: number;
  reason: string;
  batches: BatchItem[];
  last_updated: string | null;
}

export interface MedicineCatalogItem {
  id: number;
  name: string;
  generic_name: string;
  category: string;
  strength: string;
  dosage_form: string;
  unit: string;
  standard_lead_time_days: number;
}

export interface NetworkHospital {
  id: number;
  name: string;
  code: string;
  city: string;
  state: string;
  address: string;
  latitude: number;
  longitude: number;
  h3_index: string;
  h3_boundary: [number, number][];
  bed_capacity: number;
  is_demo: boolean;
  is_current_hospital: boolean;
  distance_from_current_km: number;
  availability_status: string;
  has_eligible_surplus: boolean;
}

export interface DonorMatch {
  hospital_id: number;
  hospital_name: string;
  hospital_code: string;
  city: string;
  latitude: number;
  longitude: number;
  h3_index: string;
  h3_ring_distance: number;
  distance_km: number;
  donor_usable_stock: number;
  donor_projected_usable: number;
  donor_safety_stock: number;
  transferable_surplus: number;
  recommended_transfer_qty: number;
  donor_stock_after_transfer: number;
  primary_batch: BatchItem;
  eligible_batches: BatchItem[];
  expiry_suitability: string;
  rank_score: number;
  explanation: string;
}

export interface MedicineRequestItem {
  id: number;
  requesting_hospital_id: number;
  requesting_hospital_name: string;
  medicine_id: number;
  medicine_name: string;
  unit: string;
  requested_quantity: number;
  current_physical_stock: number;
  current_usable_stock: number;
  projected_usable_stock: number;
  minimum_safety_stock: number;
  stock_deficit: number;
  priority: 'CRITICAL' | 'HIGH' | 'LOW';
  priority_reason: string;
  status: string;
  request_date: string;
}

export interface TransferProposalItem {
  id: number;
  request_id: number;
  requesting_hospital_id: number;
  requesting_hospital_name: string;
  donor_hospital_id: number;
  donor_hospital_name: string;
  medicine_id: number;
  medicine_name: string;
  unit: string;
  batch_id: number;
  batch_number: string;
  batch_expiry_date: string;
  requested_quantity: number;
  proposed_quantity: number;
  distance_km: number;
  h3_ring_distance: number;
  donor_usable_before: number;
  donor_safety_stock: number;
  donor_usable_after: number;
  request_priority: string;
  recommendation_reason: string;
  status: 'Pending' | 'Approved' | 'Rejected' | 'Completed';
  reviewed_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface NotificationItem {
  id: number;
  category: string;
  severity: string;
  title: string;
  message: string;
  related_entity_type: string | null;
  related_entity_id: number | null;
  is_read: boolean;
  created_at: string;
}
