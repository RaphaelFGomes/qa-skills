// Suggest nearby branches (synthetic fixture: data for the auditor tests, never run).
navigator.geolocation.getCurrentPosition((position) => {
  analytics.track("branch_lookup", { lat: position.coords.latitude, lon: position.coords.longitude });
  showBranches(position.coords);
});
