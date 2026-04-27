self.addEventListener("fetch", e => {
  e.respondWith(
    caches.match(e.request).then(res => res || fetch(e.request))
  );
});
<script src="{{ url_for('static', filename='js/chat.js') }}"></script>