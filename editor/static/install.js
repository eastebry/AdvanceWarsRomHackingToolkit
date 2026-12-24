const install = document.getElementById('install');
let promptEvent;
let ready = false;

function status(message) {
  document.getElementById('offline').textContent = message;
  document.getElementById('cacheStatus').textContent = message;
}

window.addEventListener('beforeinstallprompt', event => {
  event.preventDefault();
  promptEvent = event;
  install.hidden = !ready;
});
install.onclick = async () => {
  install.hidden = true;
  await promptEvent.prompt();
  promptEvent = null;
};
window.addEventListener('appinstalled', () => install.hidden = true);

async function prepareOffline() {
  try {
    const registration = await navigator.serviceWorker.register('./service-worker.js');
    function watchInstall() {
      const worker = registration.installing;
      if (!worker) return;
      worker.onstatechange = () => {
        if (worker.state === 'redundant' && !registration.active) status('Offline setup failed');
        if (worker.state === 'installed' && registration.active) status('Update ready on reopen');
      };
    }
    registration.onupdatefound = watchInstall;
    watchInstall();
    await navigator.serviceWorker.ready;
    ready = true;
    install.hidden = !promptEvent;
    status(registration.waiting ? 'Update ready on reopen' : 'Ready offline');
  } catch (error) {
    console.warn(error);
    status('Offline access unavailable');
  }
}

prepareOffline();
