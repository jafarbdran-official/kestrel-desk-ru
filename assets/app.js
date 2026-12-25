/* small, dependency-free behaviour */
(function () {
  var body = document.body;
  if (/[?&]mode=day/.test(location.search)) body.classList.add('day');
  var modeBtn = document.getElementById('modeBtn');
  if (modeBtn) modeBtn.addEventListener('click', function () {
    body.classList.toggle('day');
    try { localStorage.setItem('jb-mode', body.classList.contains('day') ? 'day' : 'night'); } catch (e) {}
  });

  var topbar = document.querySelector('.topbar');
  var menuBtn = document.getElementById('menuBtn');
  if (menuBtn && topbar) menuBtn.addEventListener('click', function () {
    var open = topbar.classList.toggle('open');
    menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
  });

  var searchBtn = document.getElementById('searchBtn');
  var searchBar = document.getElementById('searchBar');
  var input = document.getElementById('q');
  var results = document.getElementById('results');
  var index = null;

  function render(items) {
    if (!items.length) { results.innerHTML = '<a><small>لا نتائج</small>جرّب كلمة أخرى</a>'; return; }
    results.innerHTML = items.slice(0, 8).map(function (r) {
      return '<a href="' + (document.body.getAttribute('data-base')||'') + r.u + '"><small>' + r.c + ' · ' + r.d + '</small>' + r.t + '</a>';
    }).join('');
  }

  if (searchBtn && searchBar && input) {
    searchBtn.addEventListener('click', function () {
      var hidden = searchBar.hasAttribute('hidden');
      if (hidden) { searchBar.removeAttribute('hidden'); input.focus(); } else { searchBar.setAttribute('hidden', ''); }
    });
    input.addEventListener('input', function () {
      var q = input.value.trim();
      if (q.length < 2) { results.innerHTML = ''; return; }
      var run = function () {
        var needle = q.toLowerCase();
        render(index.filter(function (r) {
          return (r.t + ' ' + r.s + ' ' + r.c).toLowerCase().indexOf(needle) > -1;
        }));
      };
      if (index) return run();
      fetch((document.body.getAttribute('data-base')||'')+'/assets/search.json').then(function (r) { return r.json(); }).then(function (d) { index = d; run(); })
        .catch(function () { results.innerHTML = '<a><small>تعذّر البحث</small>حاول مرة أخرى</a>'; });
    });
  }

  document.querySelectorAll('[data-share="copy"]').forEach(function (b) {
    b.addEventListener('click', function () {
      var url = location.href;
      var done = function () { b.textContent = 'تم النسخ'; setTimeout(function () { b.textContent = 'نسخ الرابط'; }, 1800); };
      if (navigator.clipboard) navigator.clipboard.writeText(url).then(done, done);
      else { var t = document.createElement('textarea'); t.value = url; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove(); done(); }
    });
  });
})();
