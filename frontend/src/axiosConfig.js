import axios from "axios";

const apiBaseUrl = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");

const axiosInstance = axios.create({
  baseURL: apiBaseUrl,
  withCredentials: true, // Enable credentials for Django session auth
  headers: {
    "Content-Type": "application/json",
  },
});

// Normalize API paths to avoid Django APPEND_SLASH redirect issues (which can break POST).
axiosInstance.interceptors.request.use((config) => {
  const url = config.url;
  if (typeof url === "string" && !url.startsWith("http")) {
    const [pathPart, query = ""] = url.split("?");
    if (pathPart && !pathPart.endsWith("/") && !pathPart.includes(".")) {
      config.url = `${pathPart}/${query ? `?${query}` : ""}`;
    }
  }
  return config;
});

// Add response interceptor for better error handling
axiosInstance.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response) {
      // Server responded with error status
      console.error("API Error:", error.response.status, error.response.data);
    } else if (error.request) {
      // Request made but no response
      console.error("Network Error: No response from server");
    } else {
      // Something else happened
      console.error("Error:", error.message);
    }
    return Promise.reject(error);
  }
);

export default axiosInstance;
