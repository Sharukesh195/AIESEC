import { createClient } from '@supabase/supabase-js'

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL || ''
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY || ''

export const isDevLocalAuth = import.meta.env.VITE_DEV_LOCAL_AUTH === 'true'

export const supabase =
  supabaseUrl && supabaseAnonKey && !isDevLocalAuth
    ? createClient(supabaseUrl, supabaseAnonKey)
    : null
