// ── Auth ────────────────────────────────────────────────────────────────────
export interface AuthTokens {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export interface LoginPayload {
  email: string
  password: string
}

// ── User ────────────────────────────────────────────────────────────────────
export type UserRole = 'super_admin' | 'admin' | 'member'

export interface User {
  id: string
  email: string
  full_name: string
  phone?: string | null
  role: UserRole
  is_active: boolean
  tenant_id: string | null
  /** S3 object key for the user's profile picture. Resolve to a URL via /files/presign-get */
  avatar_key?: string | null
  created_at: string
  updated_at: string
}

// ── Enums ────────────────────────────────────────────────────────────────────
export type Gender = 'male' | 'female' | 'other'
export type MaritalStatus = 'never_married' | 'divorced' | 'widowed' | 'awaiting_divorce'
export type ProfileStatus = 'draft' | 'active' | 'suspended' | 'matched' | 'pending' | 'declined'
export type ProfileFor = 'self' | 'daughter' | 'son' | 'relative'
export type Rashi = 'mesha' | 'vrishabha' | 'mithuna' | 'karka' | 'simha' | 'kanya' | 'tula' | 'vrishchika' | 'dhanu' | 'makara' | 'kumbha' | 'meena'
export type Star = 'ashwini' | 'bharani' | 'krittika' | 'rohini' | 'mrigashira' | 'ardra' | 'punarvasu' | 'pushya' | 'ashlesha' | 'magha' | 'purva_phalguni' | 'uttara_phalguni' | 'hasta' | 'chitra' | 'swati' | 'vishakha' | 'anuradha' | 'jyeshtha' | 'moola' | 'purva_ashadha' | 'uttara_ashadha' | 'shravana' | 'dhanishtha' | 'shatabhisha' | 'purva_bhadrapada' | 'uttara_bhadrapada' | 'revati'
export type Dhosam = 'none' | 'chevvai' | 'rahu' | 'kethu' | 'shani' | 'multiple'
export type Qualification = 'below_10th' | 'sslc' | 'hsc' | 'diploma' | 'bachelor' | 'master' | 'doctorate' | 'professional' | 'other'
export type IncomeRange = 'below_2l' | '2_to_5l' | '5_to_10l' | '10_to_20l' | '20_to_50l' | 'above_50l'

// ── Profile ─────────────────────────────────────────────────────────────────
export interface Profile {
  id: string
  user_id: string
  tenant_id: string

  // Personal
  gender: Gender | null
  date_of_birth: string | null
  time_of_birth: string | null
  height_cm: number | null
  weight_kg: number | null
  complexion: string | null
  blood_group: string | null
  marital_status: MaritalStatus | null
  disabilities: string | null

  // Religious / cultural
  religion: string | null
  caste: string | null
  sub_caste: string | null
  gotra: string | null
  mother_tongue: string | null

  // Horoscope / birth
  birth_place: string | null
  rashi: Rashi | null
  star: Star | null
  dhosam: Dhosam | null
  manglik: boolean | null
  horoscope_key: string | null

  // Professional
  qualification: Qualification | null
  profession: string | null
  working_at: string | null
  income_range: IncomeRange | null

  // Location
  city: string | null
  state: string | null
  country: string | null
  native_place: string | null
  current_location: string | null

  // Family
  father_name: string | null
  father_occupation: string | null
  mother_name: string | null
  mother_occupation: string | null
  siblings_details: string | null

  // Contact
  mobile: string | null
  whatsapp: string | null

  // Photos
  photo_keys: string[] | null

  // Privacy
  personal_visible: boolean
  photo_visible: boolean
  birth_visible: boolean
  professional_visible: boolean
  family_visible: boolean
  contact_visible: boolean
  horoscope_visible: boolean
  /** Not even accepted people see the photos. Missing on older servers. */
  photos_centre_only?: boolean | null

  // Joining. Sent only to the person and to staff, and missing on older servers.
  filled_for?: ProfileFor | null
  /** The last finished step of five. Blank for whoever did not join in steps. */
  join_step?: number | null

  // Status & audit
  status: ProfileStatus
  /** Why the centre declined. Sent only to the person and to staff. */
  decline_reason?: string | null
  /** The person cannot ask again. Missing on older servers. */
  decline_final?: boolean | null
  created_at: string
  updated_at: string

  // Derived from user (populated by backend)
  full_name?: string | null
  // "accepted" when viewer has a mutually confirmed shortlist connection with this profile
  connection_status?: string | null
}

// ── Partner Preference ───────────────────────────────────────────────────────
export interface PartnerPreference {
  id: string
  profile_id: string
  age_min: number | null
  age_max: number | null
  height_min_cm: number | null
  height_max_cm: number | null
  weight_min_kg: number | null
  weight_max_kg: number | null
  qualifications: Qualification[]
  income_ranges: IncomeRange[]
  marital_statuses: MaritalStatus[]
  current_locations: string[]
  native_locations: string[]
  castes: string[]
  religions: string[]
  dhosam: Dhosam[]
  rashi: Rashi[]
  star: Star[]
  updated_at: string
}

export interface ProfileListItem {
  id: string
  user_id: string
  gender: Gender | null
  date_of_birth: string | null
  city: string | null
  state: string | null
  profession: string | null
  status: ProfileStatus
}

// ── Pagination ───────────────────────────────────────────────────────────────
export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  size: number
  pages: number
  /** Set when the member must add a community before seeing profiles. */
  caste_missing?: boolean
}

// ── Membership Plans ─────────────────────────────────────────────────────────
export interface TenantPlan {
  id: string
  name: string
  tagline: string | null
  duration_months: number
  base_price_inr: number
  effective_price_inr: number
  has_override: boolean
  description: string | null
  features: string[] | null
  is_active: boolean
  sort_order: number
  /** Null is no limit. Older servers do not say, and neither for the next. */
  max_interests?: number | null
  may_set_price?: boolean
}

export type SubscriptionStatus = 'active' | 'expired' | 'cancelled'

export interface Subscription {
  id: string
  user_id: string
  tenant_id: string
  plan_template_id: string
  plan_name: string
  plan_tagline: string | null
  duration_months: number
  price_paid_inr: number
  starts_at: string
  expires_at: string
  status: SubscriptionStatus
  notes: string | null
  created_by_id: string | null
  created_at: string
  updated_at: string
  /** Null is no limit. Older servers do not say, and none of the next. */
  interests_allowed?: number | null
  /** Only for the member's own plan. */
  interests_used?: number | null
  /** Only in the staff's list. */
  member_name?: string | null
  profile_id?: string | null
}

// ── Payments ─────────────────────────────────────────────────────────────────
export interface Payment {
  id: string
  plan_name: string
  duration_months: number
  /** A decimal number as text. */
  price_inr: string
  reference: string | null
  has_proof: boolean
  status: 'waiting' | 'confirmed' | 'refused'
  created_at: string
  decided_at: string | null
}

export interface PaymentRow extends Payment {
  member_name: string | null
  profile_id: string | null
}

export interface PaymentDetail extends PaymentRow {
  proof_url: string | null
  note: string | null
  /** What confirming would do now. Null once it is decided. */
  starts_at: string | null
  ends_at: string | null
  /** Left of the present plan, and included in `ends_at`. */
  days_added: number
  same_reference: { member_name: string | null; status: Payment['status']; created_at: string }[]
}

// ── Tenant ───────────────────────────────────────────────────────────────────
export type CentrePackage = 'starter' | 'growth' | 'enterprise'

export interface Tenant {
  id: string
  name: string
  slug: string
  domain: string | null
  contact_email: string
  plan: CentrePackage
  max_users: number
  max_admins: number
  is_active: boolean
  contact_person: string | null
  contact_number: string | null
  whatsapp_number: string | null
  pin: string | null
  upi_id: string | null
  upi_name: string | null
  upi_qr_key: string | null
  payment_whatsapp: string | null
  castes: string[] | null
  self_registration_enabled: boolean
  active_members_count: number
  can_override_plan_prices: boolean
  /** The next four are undefined on older servers. */
  address?: string | null
  turned_off_reason?: string | null
  staff_count?: number
  staff_seen_at?: string | null
  created_at: string
  updated_at: string
}

export interface TenantCreate {
  name: string
  slug: string
  domain?: string | null
  contact_email: string
  address?: string | null
  plan: CentrePackage
  max_users: number
  max_admins: number
  contact_person: string
  contact_number: string
  whatsapp_number?: string | null
  pin: string
  upi_id?: string | null
  castes?: string[]
}

export type TenantUpdate = Partial<TenantCreate> & {
  is_active?: boolean
  turned_off_reason?: string
  can_override_plan_prices?: boolean
}

export interface StaffMember {
  id: string
  full_name: string
  phone: string | null
  email: string | null
  state: 'invited' | 'active' | 'off'
  /** To the day. */
  seen_at: string | null
}

export interface StaffPerson {
  full_name: string
  phone?: string
  email?: string
}

/** The platform's own plan, before a centre sets its price. */
export interface PlanTemplate {
  id: string
  name: string
  duration_months: number
  base_price_inr: string
  is_active: boolean
  /** Undefined on older servers, which cannot change it. */
  max_interests?: number | null
}

export interface Activity {
  id: string
  at: string
  action: string
  by_id: string | null
  by_name: string | null
  centre_id: string | null
  about: Record<string, string | number | null>
}

// ── Tenant Payment Info ──────────────────────────────────────────────────────
export interface TenantPaymentInfo {
  upi_id: string | null
  upi_name: string | null
  upi_qr_key: string | null
  payment_whatsapp: string | null
  tenant_name: string | null
  contact_number?: string | null
}

// ── Matches ──────────────────────────────────────────────────────────────────
export type Choice =
  | 'age'
  | 'height'
  | 'weight'
  | 'marital'
  | 'education'
  | 'income'
  | 'lives_in'
  | 'native_place'
  | 'community'
  | 'religion'
  | 'dhosam'
  | 'rashi'
  | 'star'

export interface MatchInterest {
  id: string
  /** False if the other family sent it. */
  sent: boolean
  status: ShortlistStatus
  note: string | null
  created_at: string
}

export interface Match {
  profile: Profile
  /** Undefined on older servers, which have to be asked for each picture. */
  photo_url?: string | null
  /** The choices that this member has made. `fits` is null if the profile does not show it. */
  fit: { choice: Choice; fits: boolean | null }[]
  interest: MatchInterest | null
  /** Undefined on older servers, which cannot save. */
  saved?: boolean
}

export interface SavedMatch extends Match {
  saved_at: string
}

export interface MatchPage extends PaginatedResponse<Match> {
  /** Ages that would find `more` people, if nobody was found. */
  wider_ages?: { age_min: number | null; age_max: number | null; more: number } | null
  /** From an older server, without filters, order or saving. */
  basic?: boolean
}

export interface InterestAllowance {
  has_plan: boolean
  /** Null without a limit. */
  left: number | null
}

export interface Message {
  kind:
    | 'interest_received'
    | 'interest_accepted'
    | 'announcement'
    | 'plan_started'
    | 'payment_not_found'
    | 'plan_ending'
    | 'plan_ended'
  at: string
  profile_id: string | null
  name: string | null
  title: string | null
  body: string | null
  ends_at: string | null
}

// ── The centre's day ─────────────────────────────────────────────────────────
export type WaitingKind = 'approval' | 'payment' | 'report'

export interface Today {
  waiting: { kind: WaitingKind; count: number; oldest_at: string | null }[]
  plans_ending: number
  /** `id` is the profile to approve, the payment to confirm, or the report. */
  longest: { kind: WaitingKind; id: string; name: string | null; since: string }[]
  members: { visible: number; hidden: number; married: number; new_this_month: number }
  setup: Record<SetupStep, boolean>
}

export type SetupStep = 'logo' | 'payment' | 'communities' | 'prices' | 'joining'

export interface MemberPlan {
  id: string
  name: string
  months: number
  /** A decimal number as text. */
  price_paid_inr: string
  status: SubscriptionStatus
  starts_at: string
  expires_at: string
}

export interface MemberRow {
  profile_id: string
  name: string
  date_of_birth: string | null
  city: string | null
  status: ProfileStatus
  created_at: string
  /** Missing on older servers. */
  plan?: MemberPlan | null
}

export type MemberPage = PaginatedResponse<MemberRow>

export interface StaffNote {
  id: string
  body: string
  created_at: string
}

export interface MemberOverview {
  phone_checked: boolean
  plans: MemberPlan[]
  interests: {
    id: string
    profile_id: string
    name: string
    sent: boolean
    status: ShortlistStatus
    created_at: string
  }[]
  interests_used: number | null
  interests_allowed: number | null
  notes: StaffNote[]
  duplicates: { profile_id: string; name: string; created_at: string }[]
}

export interface MemberReport {
  id: string
  reporter_name: string | null
  reported_name: string | null
  /** Missing on older servers. */
  reported_profile_id?: string | null
  reason: string
  details: string | null
  status: string
  resolution_note: string | null
  resolved_at: string | null
  created_at: string
}

// ── API Error ────────────────────────────────────────────────────────────────
// ── Public / Self-Registration ──────────────────────────────────────────────────
export interface TenantPublicInfo {
  name: string
  slug: string
  logo_key: string | null
  self_registration_enabled: boolean
  phone_otp_enabled: boolean
  /** A verified phone is enough. Older servers do not say, and want a password. */
  code_only_joining?: boolean
}

export interface SelfRegisterPayload {
  full_name: string
  email?: string
  /** E.164 phone number — required for OTP verification */
  phone: string
  /** These two are needed unless `code_only_joining` is true. */
  gender?: Gender
  password?: string
  /** 0: the person goes on to the profile steps. */
  join_step?: 0
  /** Firebase ID token from phone OTP confirmation — sent to backend for verification */
  phone_firebase_token?: string
}

export interface SelfRegistrationStatus {
  enabled: boolean
  join_url_slug: string | null
}

// ── API Error ──────────────────────────────────────────────────────────────────
export interface ApiError {
  detail: string | { msg: string; type: string }[]
}

// ── Shortlist ────────────────────────────────────────────────────────────────
export type ShortlistStatus = 'shortlisted' | 'accepted' | 'rejected'

export interface ShortlistEntry {
  id: string
  tenant_id: string
  from_profile_id: string
  to_profile_id: string
  status: ShortlistStatus
  note: string | null
  created_at: string
  updated_at: string
}

export interface ShortlistList {
  items: ShortlistEntry[]
  total: number
}

export interface InterestEntry {
  shortlist_id: string
  status: ShortlistStatus
  note: string | null
  created_at: string
  profile: Profile
  /** Undefined on older servers, which have to be asked for each picture. */
  photo_url?: string | null
}

export interface InterestList {
  items: InterestEntry[]
  total: number
  page: number
  size: number
  pages: number
}

// ── Adding members ────────────────────────────────────────────────────────────
export interface NewMember {
  full_name: string
  gender: Gender
  phone?: string
  email?: string
}

export interface AddedMember {
  /** Null if an older server did not say which one it is. */
  profile_id: string | null
  temp_password: string
}

export interface ListedMember {
  row: number
  status: 'ready' | 'known' | 'fix'
  /** A key under `bulk.problem`. */
  problem: string | null
  full_name: string
  email: string | null
  phone: string | null
  gender: string | null
}

export interface BulkCheck {
  ready: number
  known: number
  fix: number
  rows: ListedMember[]
}
