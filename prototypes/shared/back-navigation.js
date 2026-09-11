(function attachFoodCookBackNavigation(global) {
  const callbacks = [];

  function register(callback) {
    if (typeof callback !== 'function') return () => {};
    callbacks.push(callback);
    return () => {
      const index = callbacks.lastIndexOf(callback);
      if (index >= 0) callbacks.splice(index, 1);
    };
  }

  function closeOpenDetails() {
    const details = [...global.document.querySelectorAll('details[open]')]
      .filter(item => !item.classList.contains('state-inspector'))
      .pop();
    if (!details) return false;
    details.open = false;
    return true;
  }

  function handle() {
    for (let index = callbacks.length - 1; index >= 0; index -= 1) {
      try {
        if (callbacks[index]() === true) return true;
      } catch (error) {
        // A page-specific handler must never turn the Android back key into a crash.
      }
    }
    return closeOpenDetails();
  }

  global.FoodCookBackNavigation = { register, handle };
})(window);
