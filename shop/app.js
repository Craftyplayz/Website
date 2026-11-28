(function () {
  var $ = function (id) { return document.getElementById(id); };
  var st = $('status');
  var COLOURS = ['white', 'light_gray', 'gray', 'black', 'brown', 'red', 'orange', 'yellow', 'lime', 'green', 'cyan', 'light_blue', 'blue', 'purple', 'magenta', 'pink'];
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  fetch('/shop/data.json').then(function (r) {
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return r.json();
  }).then(function (d) {
    $('shop-name').textContent = d.shop;
    var lists = {}, last;
    function slug(s) { return s.toLowerCase().replace(/[^a-z0-9]+/g, '-'); }
    // floor guide: one line per floor with its sections, each a jump link
    var guide = $('products').appendChild(el('ol', 'guide'));
    d.floors.forEach(function (f, n) {
      var li = guide.appendChild(el('li'));
      var a = li.appendChild(el('a', 'guide-floor', f.label ? f.name : 'Floor ' + (n + 1) + ' · ' + f.name)); a.href = '#' + slug(f.name);
      var secs = li.appendChild(el('span', 'guide-secs'));
      f.sections.forEach(function (s2) { if (f.sections.length < 2) return; var b = secs.appendChild(el('a', null, s2)); b.href = '#' + slug(s2); });
    });
    d.floors.forEach(function (f, n) {
      $('products').appendChild(el('h3', 'floor', f.label || 'Floor ' + (n + 1) + ' · ' + f.name)).id = slug(f.name);
      f.sections.forEach(function (s) {
        $('products').appendChild(el('h4', 'shelf', s)).id = slug(s);
        last = lists[f.name + '/' + s] = $('products').appendChild(el('ul', 'niches'));
      });
    });
    d.products.forEach(function (p, i) {
      var ul = lists[p.floor + '/' + p.section] || last; // an item with a typo in its floor still shows
      var li = el('li', 'niche');
      var img = new Image(40, 40);
      img.alt = '';
      if (i > 8) img.loading = 'lazy';
      img.src = d.icons.replace('{id}', encodeURIComponent(p.id));
      var box = el('div', 'icon'); box.appendChild(img);
      var t = el('div', 'txt');
      t.appendChild(el('h5', 'name', p.name));
      t.appendChild(el('p', 'price', p.price));
      if (p.note) t.appendChild(el('p', 'note', p.note));
      (p.links || (p.link ? [p.link] : [])).forEach(function (l) { var a = t.appendChild(el('a', 'note', l.text)); a.href = l.url; });
      li.appendChild(box); li.appendChild(t);
      li.dataset.id = p.id;
      if (p.colours) li.dataset.colours = p.colours;
      ul.appendChild(li);
    });
    $('req-text').textContent = d.requests.text;
    $('req-ex').textContent = d.requests.examples;
    d.requests.contacts.forEach(function (c) {
      var link = el('a', null, c.name + ' on Discord');
      link.href = c.url; link.target = '_blank'; link.rel = 'noopener';
      $('contacts').appendChild(el('li')).appendChild(link);
    });
    $('casino-floor').textContent = d.casino.floor;
    $('casino-lead').textContent = d.casino.lead;
    var groups = {};
    [[false, 'Free games'], [true, 'Paid games']].forEach(function (p) {
      $('games').appendChild(el('h3', 'floor', p[1]));
      groups[p[0]] = $('games').appendChild(el('ul', 'niches'));
    });
    d.casino.games.forEach(function (g) {
      var link = el('a', 'niche');
      link.href = '/shop/' + g.slug + '/';
      var img = new Image(40, 40); img.alt = ''; img.loading = 'lazy';
      img.src = d.icons.replace('{id}', encodeURIComponent(g.icon));
      var box = el('div', 'icon'); box.appendChild(img);
      var t = el('div', 'txt');
      t.appendChild(el('h3', 'name', g.name));
      t.appendChild(el('p', 'price', g.price + (g.players ? ' · ' + g.players + ' players' : '')));
      t.appendChild(el('p', g.open ? 'note open' : 'note', g.open ? 'Open now' : 'Coming soon'));
      link.appendChild(box); link.appendChild(t);
      groups[!!g.paid].appendChild(el('li')).appendChild(link);
    });
    // live stock: counted from the shop's chests every 5 min by Z:\shop-stock (server); missing file = no stock lines
    fetch('https://assets.craftyplayz.com/minecraft/shop-stock.json', { cache: 'no-store' }).then(function (r) {
      if (!r.ok) throw Error(r.status);
      return r.json();
    }).then(function (st) {
      var when = 'Counted ' + new Date(st.updated).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' });
      // free section: whatever is in the free chests right now, with counts, never "Sold out" (owner 2026-11-28)
      var freeFloor = d.floors.filter(function (f) { return f.name === 'Free items'; })[0];
      if (st.free && freeFloor) freeFloor.sections.forEach(function (s) {
        var ul = lists[freeFloor.name + '/' + s]; if (!ul) return;
        ul.textContent = '';
        var ids = Object.keys(st.free).sort(function (a, b) { return st.free[b] - st.free[a]; });
        if (!ids.length) { ul.appendChild(el('li', 'niche')).appendChild(el('p', 'note', 'Empty right now. Check back soon.')); return; }
        ids.forEach(function (id) {
          var p = d.products.filter(function (x) { return x.id === id; })[0];
          var li = ul.appendChild(el('li', 'niche')), box = el('div', 'icon'), img = new Image(40, 40);
          img.alt = ''; img.loading = 'lazy'; img.src = d.icons.replace('{id}', encodeURIComponent(id)); box.appendChild(img);
          var t = el('div', 'txt');
          t.appendChild(el('h5', 'name', p ? p.name : id.split('_').map(function (w) { return w.charAt(0).toUpperCase() + w.slice(1); }).join(' ')));
          t.appendChild(el('p', 'price', 'Free, take as much as you want'));
          var n = el('p', 'stock', st.free[id].toLocaleString('en-GB') + ' in the chests'); n.title = when; t.appendChild(n);
          li.appendChild(box); li.appendChild(t);
        });
      });
      // prices: the in-game frame names win over data.json (owner 2026-11-28), e.g. "2 Stacks per Diamond" -> "2 stacks per diamond"
      if (st.prices) document.querySelectorAll('.niche[data-id]').forEach(function (li) {
        var ids = li.dataset.colours ? [li.dataset.id].concat(COLOURS.map(function (c) { return li.dataset.colours.replace('{c}', c); })) : [li.dataset.id];
        var fp = ids.map(function (id) { return st.prices[id]; }).filter(Boolean)[0];
        if (!fp) return;
        var text = fp.charAt(0).toUpperCase() + fp.slice(1).toLowerCase() + (li.dataset.colours ? ', all colours' : '');
        li.querySelector('.price').textContent = text;
      });
      document.querySelectorAll('.niche[data-id]').forEach(function (li) {
        // "all colours" products ("colours": "{c}_wool") get the total plus one count per dye colour
        var ids = li.dataset.colours ? COLOURS.map(function (c) { return li.dataset.colours.replace('{c}', c); }) : [li.dataset.id];
        var n = ids.reduce(function (sum, id) { return sum + (st.items[id] || 0); }, 0);
        var p = el('p', n ? 'stock' : 'stock out', n ? n.toLocaleString('en-GB') + ' in stock' : 'Sold out');
        p.title = when;
        var txt = li.querySelector('.txt');
        txt.insertBefore(p, li.querySelector('.price').nextSibling);
        if (!li.dataset.colours || !n) return;
        var grid = el('ul', 'colours');
        ids.forEach(function (id, k) {
          var c = st.items[id] || 0, name = COLOURS[k].replace('_', ' ');
          var cell = grid.appendChild(el('li', c ? '' : 'out'));
          var img = new Image(16, 16); img.alt = ''; img.loading = 'lazy';
          img.src = d.icons.replace('{id}', encodeURIComponent(id));
          cell.appendChild(img);
          cell.appendChild(el('span', '', c ? c.toLocaleString('en-GB') : '0'));
          cell.title = name.charAt(0).toUpperCase() + name.slice(1) + ': ' + (c ? c.toLocaleString('en-GB') + ' in stock' : 'sold out');
        });
        txt.appendChild(grid);
      });
    }).catch(function () { });
    // recent sales, no names: written by the shop-log container on the server
    fetch('https://assets.craftyplayz.com/minecraft/shop-sales.json', { cache: 'no-store' }).then(function (r) {
      if (!r.ok) throw Error(r.status);
      return r.json();
    }).then(function (j) {
      var list = j.sales.slice(0, 8);
      if (!list.length) return;
      var ago = function (t) {
        var m = Math.round((Date.now() / 1000 - t) / 60);
        return m < 60 ? m + ' min ago' : m < 1440 ? Math.round(m / 60) + ' h ago' : Math.round(m / 1440) + ' days ago';
      };
      list.forEach(function (s) {
        var li = $('sales-list').appendChild(el('li'));
        li.appendChild(el('span', '', s.items.map(function (i) { return i.n.toLocaleString('en-GB') + ' ' + i.name; }).join(', ')));
        li.appendChild(el('small', '', ago(s.t)));
      });
      $('sales').hidden = false;
    }).catch(function () { });
    document.querySelectorAll('.storey').forEach(function (s) { s.hidden = false; });
    st.hidden = true;
  }).catch(function (e) {
    st.className = 'status error';
    st.textContent = 'The gates of Isengard are shut: the price list could not be loaded (' + e.message + '). Please try again shortly.';
  });
})();
