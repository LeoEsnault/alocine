const API = "http://localhost:8091";

export const apiFetch = (path, options) => fetch(`${API}${path}`, options);
