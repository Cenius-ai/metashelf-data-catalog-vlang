/* Metashelf — minimal progressive enhancement (external file: CSP 'self');
   password visibility, inline archive confirm, and double-submit guarding. */

(function () {
  'use strict';

  function setupPasswordToggles() {
    document.querySelectorAll('[data-password-toggle]').forEach(function (button) {
      var selector = button.getAttribute('data-target');
      var input = selector ? document.querySelector(selector) : null;
      if (!input) return;
      button.addEventListener('click', function () {
        var masked = input.type === 'password';
        input.type = masked ? 'text' : 'password';
        button.setAttribute('aria-pressed', masked ? 'true' : 'false');
        button.textContent = masked ? 'Hide' : 'Show';
        button.setAttribute('aria-label', masked ? 'Hide password' : 'Show password');
        input.focus();
      });
    });
  }

  function setupRevealPanels() {
    document.querySelectorAll('[data-reveal-target]').forEach(function (trigger) {
      var panel = document.querySelector(trigger.getAttribute('data-reveal-target'));
      if (!panel) return;
      trigger.setAttribute('aria-expanded', panel.hasAttribute('hidden') ? 'false' : 'true');
      trigger.addEventListener('click', function () {
        var isOpen = !panel.hasAttribute('hidden');
        if (isOpen) {
          panel.setAttribute('hidden', '');
          trigger.setAttribute('aria-expanded', 'false');
        } else {
          panel.removeAttribute('hidden');
          trigger.setAttribute('aria-expanded', 'true');
          var focusable = panel.querySelector('button, input, textarea, select');
          if (focusable) focusable.focus();
        }
      });
    });
  }

  function setupForms() {
    document.querySelectorAll('form').forEach(function (form) {
      form.addEventListener('submit', function (event) {
        var confirmText = form.getAttribute('data-confirm');
        if (confirmText && !window.confirm(confirmText)) {
          event.preventDefault();
          return;
        }
        if (form.dataset.submitting === 'true') {
          event.preventDefault();
          return;
        }
        form.dataset.submitting = 'true';
        var submitter = form.querySelector('button[type="submit"], button:not([type])');
        if (submitter) {
          submitter.disabled = true;
          var busy = submitter.getAttribute('data-busy');
          if (busy) submitter.textContent = busy;
        }
      });
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    setupPasswordToggles();
    setupRevealPanels();
    setupForms();
  });
})();
