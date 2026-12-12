// Render a receipt (synthetic fixture: data for the auditor tests, never run).
const { exec } = require("child_process");

function render(file, template) {
  exec(`render-receipt ${file}`);
  const format = new Function("data", template);
  return format(file);
}

render(process.argv[2], process.argv[3]);
