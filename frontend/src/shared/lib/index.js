
// shared/lib/index.js

export { initAuthSync } from "./authSync";
export {
  setAuthToken,
  clearAuth,
  broadcastLogin,
  broadcastLogout,
  hasAuthToken,
  getAuthToken,
  markSessionExists,
  clearSessionMarker,
  hasSessionMarker,
  markLoggedOut,
  clearLoggedOut,
  isLoggedOut,
} from "./authToken";

export {
  COOKIE_NAMES,
  getCookie,
  getJsonCookie,
  setCookie,
  clearCookie,
} from "./cookies";

export {useThemeSync,useThemeStore} from "./theme"


export { getMediaUrl } from "./media";
export {useCountdown} from './useCountdown';

export { queryClient } from "./queryClient";
export {CITY_PROVINCE_MAP,CITY_POSTAL_MAP,CITY_LIST,getPostalForCity,getProvinceForCity,getShippingFee} from './locationData'

export { readHistoryState } from "./historyState";


export { resetLocalAuth } from "./authSession";