// "Continue with Google" through Firebase. It only proves who the student is: the API checks the token and starts the app's own session.
import { ApiError } from './api'

const config = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
  storageBucket: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET,
  messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID,
  appId: import.meta.env.VITE_FIREBASE_APP_ID,
}

// With no configuration the button stays hidden, and email and password work as before.
export const googleEnabled = Boolean(config.apiKey && config.authDomain && config.projectId && config.appId)

let sdk = null
// Loaded ahead of the click: a browser blocks a popup that opens long after the click that asked for it.
export const preloadGoogle = () => {
  sdk ||= Promise.all([import('firebase/app'), import('firebase/auth')])
  return sdk
}

const failed = (message_en, message_as) => new ApiError(0, { error: { code: 'google', message_en, message_as } })

// The Firebase ID token, or null when the student closed the Google window.
export async function googleIdToken() {
  const [{ getApps, initializeApp }, { getAuth, GoogleAuthProvider, signInWithPopup, signOut }] = await preloadGoogle()
  const auth = getAuth(getApps()[0] || initializeApp(config))
  const provider = new GoogleAuthProvider()
  provider.setCustomParameters({ prompt: 'select_account' })
  try {
    const { user } = await signInWithPopup(auth, provider)
    const token = await user.getIdToken()
    await signOut(auth).catch(() => {}) // only the app's own session stays
    return token
  } catch (ex) {
    if (ex?.code === 'auth/popup-closed-by-user' || ex?.code === 'auth/cancelled-popup-request') return null
    if (ex?.code === 'auth/popup-blocked') throw failed('Your browser blocked the Google window. Allow popups for this site and try again.', 'আপোনাৰ ব্ৰাউজাৰে Google ৰ উইণ্ড\'টো বন্ধ কৰি দিছে। এই ছাইটৰ বাবে পপআপ অনুমতি দি পুনৰ চেষ্টা কৰক।')
    if (ex?.code === 'auth/network-request-failed') throw failed('Cannot reach Google. Check your connection.', 'Google ৰ সৈতে সংযোগ কৰিব পৰা নাই। আপোনাৰ ইণ্টাৰনেট পৰীক্ষা কৰক।')
    console.error('Google sign-in:', ex?.code)
    throw failed('Google sign-in is not available right now. Please use your email and password.', 'Google ৰে লগ ইন এতিয়া উপলব্ধ নহয়। ইমেইল আৰু পাছৱৰ্ড ব্যৱহাৰ কৰক।')
  }
}
