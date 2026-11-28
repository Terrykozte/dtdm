/* ============================================================================
   MyMiniCloud – Student Management Frontend Engine (Vanilla JS, Zero Deps)
   Ho tro day du CRUD MariaDB: Them, Xem, Sua, Xoa, Xoa hang loat, Tim kiem,
   Loc da dieu kien, Sap xep, Phan trang, Nhap/Xuat CSV & JSON, Thong ke KPI,
   Chuyen doi Giao dien Toi / Sang (Dark / Light Table Theme).
   ============================================================================ */
(function (global) {
  'use strict';

  var AVATAR_GRADIENTS = [
    'linear-gradient(135deg,#0284c7,#6366f1)',
    'linear-gradient(135deg,#059669,#0d9488)',
    'linear-gradient(135deg,#7c3aed,#ec4899)',
    'linear-gradient(135deg,#d97706,#ea580c)',
    'linear-gradient(135deg,#2563eb,#06b6d4)',
    'linear-gradient(135deg,#be123c,#e11d48)'
  ];

  var DIST_COLORS = ['#38bdf8', '#a78bfa', '#34d399', '#fb7185', '#fbbf24', '#2dd4bf', '#f97316'];

  function resolveApiBase() {
    var port = window.location.port;
    var host = window.location.hostname || 'localhost';
    // Neu mo truc tiep Web Frontend (:8080 hoac :8082) khong qua Nginx Gateway -> goi thang Flask (:8085)
    if (port === '8080' || port === '8082') {
      return window.location.protocol + '//' + host + ':8085/students-db';
    }
    return '/api/students-db';
  }

  function esc(str) {
    return String(str == null ? '' : str).replace(/[&<>"]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c];
    });
  }

  function strHash(str) {
    var h = 0;
    var s = String(str || '');
    for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0;
    return Math.abs(h);
  }

  function getInitials(name) {
    var parts = String(name || 'SV').trim().split(/\s+/);
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }

  function formatDateVN(iso) {
    if (!iso) return '—';
    var m = String(iso).match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return esc(iso);
    return m[3] + '/' + m[2] + '/' + m[1];
  }

  function statusClass(st) {
    if (st === 'Đã tốt nghiệp') return 'sm-st-grad';
    if (st === 'Bảo lưu') return 'sm-st-hold';
    if (st === 'Cảnh báo học vụ') return 'sm-st-warn';
    return 'sm-st-active';
  }

  function gpaMeta(gpa) {
    if (gpa === null || gpa === undefined || gpa === '') {
      return { html: '<span style="color:var(--sm-muted)">Chưa có</span>', rank: '—', color: '#94a3b8' };
    }
    var v = Number(gpa);
    var pct = Math.max(0, Math.min(100, (v / 4) * 100));
    var color = v >= 3.6 ? '#10b981' : (v >= 3.2 ? '#38bdf8' : (v >= 2.5 ? '#f59e0b' : '#f43f5e'));
    var rank = v >= 3.6 ? 'Xuất sắc' : (v >= 3.2 ? 'Giỏi' : (v >= 2.5 ? 'Khá' : 'Trung bình'));
    var html =
      '<div class="sm-gpa-box">' +
      '  <div class="sm-gpa-top">' +
      '    <strong style="color:' + color + '">' + v.toFixed(2) + '</strong>' +
      '    <span class="sm-gpa-rank" style="color:' + color + '">' + rank + '</span>' +
      '  </div>' +
      '  <div class="sm-gpa-track"><span class="sm-gpa-fill" style="width:' + pct + '%;background:' + color + '"></span></div>' +
      '</div>';
    return { html: html, rank: rank, color: color };
  }

  function ensureToastContainer() {
    var wrap = document.getElementById('sm-toast-wrap');
    if (!wrap) {
      wrap = document.createElement('div');
      wrap.id = 'sm-toast-wrap';
      wrap.className = 'sm-toast-wrap';
      document.body.appendChild(wrap);
    }
    return wrap;
  }

  function showToast(msg, type) {
    var wrap = ensureToastContainer();
    var el = document.createElement('div');
    el.className = 'sm-toast ' + (type || 'ok');
    el.textContent = msg;
    wrap.appendChild(el);
    setTimeout(function () { el.remove(); }, 3400);
  }

  function initStudentManager(rootId, options) {
    var root = document.getElementById(rootId);
    if (!root) return;

    var opts = options || {};
    var fullMode = Boolean(opts.fullMode);
    var showFullPageLink = Boolean(opts.showFullPageLink);
    var apiBase = opts.apiBase || resolveApiBase();

    var state = {
      rows: [],
      stats: null,
      page: 1,
      limit: fullMode ? 10 : 8,
      sort: 'id',
      order: 'asc',
      selected: new Set(),
      deleteTarget: null
    };

    var uid = rootId.replace(/[^a-zA-Z0-9_-]/g, '');
    function qid(name) { return document.getElementById(uid + '-' + name); }

    root.classList.add('sm-panel');
    if (localStorage.getItem('mmc_table_theme') === 'light') {
      root.classList.add('sm-light');
    }

    root.innerHTML =
      '<div class="sm-header">' +
      '  <div>' +
      '    <h2>🎓 Quản Lý Sinh Viên Trực Tuyến (MariaDB Server)</h2>' +
      '    <p class="sm-desc">CRUD thời gian thực trực tiếp trên bảng <code>students</code> trong CSDL <code>studentdb</code> qua Backend Flask API &amp; MariaDB (Port 3306).</p>' +
      '  </div>' +
      '  <div class="sm-head-right">' +
      '    <span class="sm-live-badge" id="' + uid + '-conn"><span class="sm-dot"></span> MariaDB: Đang kiểm tra...</span>' +
      '    <button class="sm-btn sm-btn-info" id="' + uid + '-theme" type="button">☀️ Giao diện sáng</button>' +
      (showFullPageLink ? '    <a class="sm-btn sm-btn-primary" href="/students.html">📊 Mở trang Quản lý đầy đủ →</a>' : '    <a class="sm-btn sm-btn-violet" href="/api/students-db" target="_blank" rel="noopener">🗄️ Backend DB UI ↗</a>') +
      '  </div>' +
      '</div>' +

      '<div class="sm-kpi-grid">' +
      '  <div class="sm-kpi" style="--kpi-accent:#38bdf8"><div class="sm-kpi-label">Tổng sinh viên</div><div class="sm-kpi-value" id="' + uid + '-k-total">—</div><div class="sm-kpi-sub" id="' + uid + '-k-shown">Đang tải dữ liệu...</div></div>' +
      '  <div class="sm-kpi" style="--kpi-accent:#34d399"><div class="sm-kpi-label">Đang theo học</div><div class="sm-kpi-value" id="' + uid + '-k-active">—</div><div class="sm-kpi-sub" id="' + uid + '-k-status-sub">Tốt nghiệp: —</div></div>' +
      '  <div class="sm-kpi" style="--kpi-accent:#a78bfa"><div class="sm-kpi-label">GPA Trung bình</div><div class="sm-kpi-value" id="' + uid + '-k-gpa">—</div><div class="sm-kpi-sub" id="' + uid + '-k-exc">Xuất sắc (≥3.6): —</div></div>' +
      '  <div class="sm-kpi" style="--kpi-accent:#fbbf24"><div class="sm-kpi-label">Chuyên ngành</div><div class="sm-kpi-value" id="' + uid + '-k-majors">—</div><div class="sm-kpi-sub" id="' + uid + '-k-topmajor">Đa dạng ngành đào tạo</div></div>' +
      '</div>' +

      (fullMode
        ? '<div class="sm-analytics" id="' + uid + '-analytics">' +
          '  <div class="sm-analytics-hd"><span>📊 Phân bổ sinh viên theo chuyên ngành</span><span id="' + uid + '-dist-total"></span></div>' +
          '  <div class="sm-dist-bar" id="' + uid + '-dist-bar"></div>' +
          '  <div class="sm-dist-legend" id="' + uid + '-dist-legend"></div>' +
          '</div>'
        : '') +

      '<div class="sm-toolbar">' +
      '  <div class="sm-toolbar-top">' +
      '    <div class="sm-actions">' +
      '      <button class="sm-btn sm-btn-primary" id="' + uid + '-add" type="button">➕ Thêm sinh viên mới</button>' +
      '      <button class="sm-btn sm-btn-violet" id="' + uid + '-import" type="button">📤 Nhập JSON</button>' +
      '      <button class="sm-btn sm-btn-success" id="' + uid + '-csv" type="button">📥 Xuất Excel CSV</button>' +
      '    </div>' +
      '    <div class="sm-actions">' +
      '      <button class="sm-btn sm-btn-warn" id="' + uid + '-reset" type="button" title="Khôi phục các sinh viên mẫu bị xóa">♻️ Dữ liệu mẫu</button>' +
      '      <button class="sm-btn sm-btn-info" id="' + uid + '-refresh" type="button" title="Tải lại từ MariaDB">🔄 Làm mới</button>' +
      '    </div>' +
      '  </div>' +
      '  <div class="sm-filters">' +
      '    <input class="sm-input sm-search" id="' + uid + '-q" placeholder="🔍 Tìm MSSV, họ tên, lớp, email, SĐT...">' +
      '    <select class="sm-select" id="' + uid + '-major"><option value="">Tất cả chuyên ngành</option></select>' +
      '    <select class="sm-select" id="' + uid + '-status">' +
      '      <option value="">Tất cả trạng thái</option>' +
      '      <option value="Đang học">Đang học</option>' +
      '      <option value="Đã tốt nghiệp">Đã tốt nghiệp</option>' +
      '      <option value="Bảo lưu">Bảo lưu</option>' +
      '      <option value="Cảnh báo học vụ">Cảnh báo học vụ</option>' +
      '    </select>' +
      '    <select class="sm-select" id="' + uid + '-gender">' +
      '      <option value="">Tất cả giới tính</option>' +
      '      <option value="Nam">Nam</option>' +
      '      <option value="Nữ">Nữ</option>' +
      '      <option value="Khác">Khác</option>' +
      '    </select>' +
      '    <button class="sm-btn sm-btn-ghost" id="' + uid + '-clear" type="button" title="Xóa bộ lọc">✕ Xóa lọc</button>' +
      '  </div>' +
      '</div>' +

      '<div class="sm-bulk-bar" id="' + uid + '-bulk">' +
      '  <span id="' + uid + '-bulk-txt">Đã chọn 0 sinh viên</span>' +
      '  <div style="display:flex;gap:8px">' +
      '    <button class="sm-btn sm-btn-sm" id="' + uid + '-bulk-clear" type="button">Bỏ chọn</button>' +
      '    <button class="sm-btn sm-btn-danger sm-btn-sm" id="' + uid + '-bulk-del" type="button">🗑️ Xóa mục đã chọn</button>' +
      '  </div>' +
      '</div>' +

      '<div class="sm-table-wrap">' +
      '  <table class="sm-table">' +
      '    <thead>' +
      '      <tr>' +
      '        <th style="width:36px"><input type="checkbox" id="' + uid + '-chk-all" title="Chọn tất cả trang này"></th>' +
      '        <th class="sortable" data-col="id">ID <span class="sm-sort-arrow">⇅</span></th>' +
      '        <th class="sortable" data-col="student_id">Mã SV <span class="sm-sort-arrow">⇅</span></th>' +
      '        <th class="sortable" data-col="fullname">Họ và Tên <span class="sm-sort-arrow">⇅</span></th>' +
      '        <th class="sortable" data-col="dob">Ngày sinh <span class="sm-sort-arrow">⇅</span></th>' +
      '        <th class="sortable" data-col="major">Chuyên ngành &amp; Lớp <span class="sm-sort-arrow">⇅</span></th>' +
      '        <th class="sortable" data-col="gpa">GPA <span class="sm-sort-arrow">⇅</span></th>' +
      '        <th class="sortable" data-col="status">Trạng thái <span class="sm-sort-arrow">⇅</span></th>' +
      '        <th>Thao tác</th>' +
      '      </tr>' +
      '    </thead>' +
      '    <tbody id="' + uid + '-tbody">' +
      '      <tr><td colspan="9" style="text-align:center;padding:28px;color:var(--sm-muted)">Đang kết nối MariaDB và tải danh sách sinh viên...</td></tr>' +
      '    </tbody>' +
      '  </table>' +
      '</div>' +

      '<div class="sm-pager">' +
      '  <div id="' + uid + '-pager-info">—</div>' +
      '  <div class="sm-pager-ctrl">' +
      '    <select class="sm-select" id="' + uid + '-limit" style="padding:5px 9px;font-size:0.82rem">' +
      '      <option value="5">5 dòng / trang</option>' +
      '      <option value="8"' + (state.limit === 8 ? ' selected' : '') + '>8 dòng / trang</option>' +
      '      <option value="10"' + (state.limit === 10 ? ' selected' : '') + '>10 dòng / trang</option>' +
      '      <option value="20">20 dòng / trang</option>' +
      '      <option value="100">Tất cả (100)</option>' +
      '    </select>' +
      '    <button class="sm-btn sm-btn-sm" id="' + uid + '-prev" type="button">← Trước</button>' +
      '    <span id="' + uid + '-page-num" style="font-weight:700;color:var(--sm-text)">1 / 1</span>' +
      '    <button class="sm-btn sm-btn-sm" id="' + uid + '-next" type="button">Sau →</button>' +
      '  </div>' +
      '</div>' +

      /* Modal 1: Add / Edit Student */
      '<div class="sm-modal-backdrop" id="' + uid + '-form-modal">' +
      '  <div class="sm-modal">' +
      '    <div class="sm-modal-hd">' +
      '      <h3 id="' + uid + '-form-title">➕ Thêm sinh viên mới</h3>' +
      '      <button class="sm-close" data-close="form-modal" type="button">&times;</button>' +
      '    </div>' +
      '    <div class="sm-err-alert" id="' + uid + '-form-err"></div>' +
      '    <form id="' + uid + '-form">' +
      '      <input type="hidden" id="' + uid + '-f-id">' +
      '      <div class="sm-form-grid">' +
      '        <div class="sm-field"><label>Mã sinh viên *</label><input class="sm-input" id="' + uid + '-f-sid" required maxlength="20" placeholder="VD: 52300888"></div>' +
      '        <div class="sm-field"><label>Họ và tên *</label><input class="sm-input" id="' + uid + '-f-name" required maxlength="100" placeholder="VD: Nguyễn Minh Tuấn"></div>' +
      '        <div class="sm-field"><label>Ngày sinh</label><input class="sm-input" id="' + uid + '-f-dob" type="date"></div>' +
      '        <div class="sm-field"><label>Giới tính</label>' +
      '          <select class="sm-select" id="' + uid + '-f-gender"><option value="Nam">Nam</option><option value="Nữ">Nữ</option><option value="Khác">Khác</option></select>' +
      '        </div>' +
      '        <div class="sm-field"><label>Chuyên ngành</label>' +
      '          <input class="sm-input" id="' + uid + '-f-major" list="' + uid + '-major-list" maxlength="80" placeholder="VD: Công nghệ thông tin">' +
      '          <datalist id="' + uid + '-major-list">' +
      '            <option value="Công nghệ thông tin"><option value="Computer Science"><option value="Data Science">' +
      '            <option value="Cybersecurity"><option value="Software Engineering"><option value="Cloud Computing">' +
      '            <option value="Information Systems"><option value="Artificial Intelligence">' +
      '          </datalist>' +
      '        </div>' +
      '        <div class="sm-field"><label>Lớp hành chính</label><input class="sm-input" id="' + uid + '-f-cls" maxlength="30" placeholder="VD: 23CNTT01"></div>' +
      '        <div class="sm-field"><label>Điểm GPA (0.00 – 4.00)</label><input class="sm-input" id="' + uid + '-f-gpa" type="number" step="0.01" min="0" max="4" placeholder="VD: 3.75"></div>' +
      '        <div class="sm-field"><label>Trạng thái học tập</label>' +
      '          <select class="sm-select" id="' + uid + '-f-status">' +
      '            <option value="Đang học">Đang học</option>' +
      '            <option value="Đã tốt nghiệp">Đã tốt nghiệp</option>' +
      '            <option value="Bảo lưu">Bảo lưu</option>' +
      '            <option value="Cảnh báo học vụ">Cảnh báo học vụ</option>' +
      '          </select>' +
      '        </div>' +
      '        <div class="sm-field"><label>Email</label><input class="sm-input" id="' + uid + '-f-email" type="email" maxlength="120" placeholder="sv@student.edu.vn"></div>' +
      '        <div class="sm-field"><label>Số điện thoại</label><input class="sm-input" id="' + uid + '-f-phone" maxlength="25" placeholder="0901234567"></div>' +
      '        <div class="sm-field full"><label>Ghi chú</label><textarea class="sm-textarea" id="' + uid + '-f-notes" maxlength="1000" placeholder="Ghi chú học tập, học bổng, đồ án..."></textarea></div>' +
      '      </div>' +
      '      <div class="sm-modal-ft">' +
      '        <button class="sm-btn" data-close="form-modal" type="button">Hủy bỏ</button>' +
      '        <button class="sm-btn sm-btn-primary" id="' + uid + '-save-btn" type="submit">💾 Lưu vào MariaDB</button>' +
      '      </div>' +
      '    </form>' +
      '  </div>' +
      '</div>' +

      /* Modal 2: View Detail */
      '<div class="sm-modal-backdrop" id="' + uid + '-view-modal">' +
      '  <div class="sm-modal">' +
      '    <div class="sm-modal-hd">' +
      '      <h3>👤 Hồ Sơ Chi Tiết Sinh Viên</h3>' +
      '      <button class="sm-close" data-close="view-modal" type="button">&times;</button>' +
      '    </div>' +
      '    <div id="' + uid + '-view-body"></div>' +
      '    <div class="sm-modal-ft">' +
      '      <button class="sm-btn" data-close="view-modal" type="button">Đóng</button>' +
      '      <button class="sm-btn sm-btn-warn" id="' + uid + '-view-edit" type="button">✏️ Chỉnh sửa</button>' +
      '      <button class="sm-btn sm-btn-danger" id="' + uid + '-view-del" type="button">🗑️ Xóa</button>' +
      '    </div>' +
      '  </div>' +
      '</div>' +

      /* Modal 3: Bulk Import JSON */
      '<div class="sm-modal-backdrop" id="' + uid + '-import-modal">' +
      '  <div class="sm-modal">' +
      '    <div class="sm-modal-hd">' +
      '      <h3>📤 Nhập Danh Sách Sinh Viên (JSON)</h3>' +
      '      <button class="sm-close" data-close="import-modal" type="button">&times;</button>' +
      '    </div>' +
      '    <div class="sm-err-alert" id="' + uid + '-imp-err"></div>' +
      '    <p class="sm-desc" style="margin:0 0 10px">Dán mảng JSON danh sách sinh viên cần nhập hàng loạt (các mã sinh viên đã tồn tại sẽ được tự động bỏ qua):</p>' +
      '    <textarea class="sm-textarea" id="' + uid + '-imp-text" style="min-height:175px;font-family:Consolas,monospace;font-size:0.82rem"></textarea>' +
      '    <div class="sm-modal-ft">' +
      '      <button class="sm-btn" id="' + uid + '-imp-sample" type="button">✨ Điền mẫu JSON</button>' +
      '      <button class="sm-btn" data-close="import-modal" type="button">Hủy</button>' +
      '      <button class="sm-btn sm-btn-primary" id="' + uid + '-imp-run" type="button">📥 Nhập vào MariaDB</button>' +
      '    </div>' +
      '  </div>' +
      '</div>' +

      /* Modal 4: Delete Confirm */
      '<div class="sm-modal-backdrop" id="' + uid + '-del-modal">' +
      '  <div class="sm-modal sm-modal-sm">' +
      '    <div class="sm-modal-hd">' +
      '      <h3>🗑️ Xác Nhận Xóa Dữ Liệu</h3>' +
      '      <button class="sm-close" data-close="del-modal" type="button">&times;</button>' +
      '    </div>' +
      '    <p id="' + uid + '-del-msg" style="color:var(--sm-sub);margin:0 0 8px"></p>' +
      '    <div class="sm-modal-ft">' +
      '      <button class="sm-btn" data-close="del-modal" type="button">Hủy bỏ</button>' +
      '      <button class="sm-btn sm-btn-danger" id="' + uid + '-del-ok" type="button">🗑️ Xóa vĩnh viễn</button>' +
      '    </div>' +
      '  </div>' +
      '</div>';

    /* ---- Theme Toggle ---- */
    var themeBtn = qid('theme');
    function syncThemeBtn() {
      var isLight = root.classList.contains('sm-light');
      themeBtn.textContent = isLight ? '🌙 Giao diện tối' : '☀️ Giao diện sáng';
    }
    syncThemeBtn();
    themeBtn.addEventListener('click', function () {
      root.classList.toggle('sm-light');
      localStorage.setItem('mmc_table_theme', root.classList.contains('sm-light') ? 'light' : 'dark');
      syncThemeBtn();
    });

    /* ---- Modal Helpers ---- */
    function openModal(suffix) {
      var el = qid(suffix);
      if (el) el.classList.add('open');
    }
    function closeModal(suffix) {
      var el = qid(suffix);
      if (el) el.classList.remove('open');
    }
    root.querySelectorAll('[data-close]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        closeModal(btn.getAttribute('data-close'));
      });
    });
    ['form-modal', 'view-modal', 'import-modal', 'del-modal'].forEach(function (m) {
      var el = qid(m);
      if (el) {
        el.addEventListener('click', function (e) {
          if (e.target === el) closeModal(m);
        });
      }
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        ['form-modal', 'view-modal', 'import-modal', 'del-modal'].forEach(closeModal);
      }
    });

    /* ---- Load Data from Backend ---- */
    function buildQueryParams() {
      var p = new URLSearchParams();
      p.set('format', 'json');
      p.set('sort', state.sort);
      p.set('order', state.order);
      var q = qid('q').value.trim();
      var m = qid('major').value;
      var st = qid('status').value;
      var gn = qid('gender').value;
      if (q) p.set('q', q);
      if (m) p.set('major', m);
      if (st) p.set('status', st);
      if (gn) p.set('gender', gn);
      return p;
    }

    async function loadData(silent) {
      var connBadge = qid('conn');
      try {
        var params = buildQueryParams();
        var results = await Promise.all([
          fetch(apiBase + '?' + params.toString(), { cache: 'no-store' }),
          fetch(apiBase + '/stats', { cache: 'no-store' })
        ]);
        var listRes = results[0];
        var statsRes = results[1];
        if (!listRes.ok) throw new Error('HTTP ' + listRes.status);
        var listData = await listRes.json();
        state.rows = Array.isArray(listData) ? listData : (listData.items || []);

        if (statsRes.ok) {
          state.stats = await statsRes.json();
          renderStats(state.stats);
        }

        connBadge.classList.remove('err');
        connBadge.innerHTML = '<span class="sm-dot"></span> MariaDB: HOẠT ĐỘNG';
        renderTable();
      } catch (err) {
        connBadge.classList.add('err');
        connBadge.innerHTML = '<span class="sm-dot"></span> Mất kết nối API';
        qid('tbody').innerHTML =
          '<tr><td colspan="9" style="text-align:center;padding:28px;color:#fb7185">' +
          'Không thể tải dữ liệu từ MariaDB (<code>' + esc(apiBase) + '</code>): ' + esc(err.message) +
          '</td></tr>';
        if (!silent) showToast('Lỗi kết nối Backend: ' + err.message, 'err');
      }
    }

    function renderStats(st) {
      qid('k-total').textContent = st.total;
      qid('k-active').textContent = st.active_count;
      qid('k-status-sub').textContent = 'Tốt nghiệp: ' + st.graduated_count + ' · Bảo lưu: ' + st.reserved_count;
      qid('k-gpa').textContent = st.avg_gpa !== null && st.avg_gpa !== undefined ? Number(st.avg_gpa).toFixed(2) : '—';
      qid('k-exc').textContent = 'Xuất sắc (≥3.6): ' + st.excellent_count + ' · Giỏi: ' + (st.good_count || 0);
      qid('k-majors').textContent = (st.majors || []).length;
      if (st.by_major && st.by_major.length) {
        qid('k-topmajor').textContent = 'Đông nhất: ' + st.by_major[0].major + ' (' + st.by_major[0].count + ')';
      } else {
        qid('k-topmajor').textContent = 'Chưa có dữ liệu';
      }

      // Cap nhat dropdown chuyen nganh
      var sel = qid('major');
      var curVal = sel.value;
      sel.innerHTML = '<option value="">Tất cả chuyên ngành</option>' +
        (st.majors || []).map(function (mj) {
          return '<option value="' + esc(mj) + '"' + (mj === curVal ? ' selected' : '') + '>' + esc(mj) + '</option>';
        }).join('');

      // Render analytics bar (fullMode)
      if (fullMode && qid('dist-bar')) {
        var barEl = qid('dist-bar');
        var legEl = qid('dist-legend');
        qid('dist-total').textContent = st.total + ' sinh viên / ' + (st.by_major || []).length + ' chuyên ngành';
        if (!st.total || !st.by_major || !st.by_major.length) {
          barEl.innerHTML = '';
          legEl.innerHTML = '<span style="color:var(--sm-muted)">Chưa có dữ liệu thống kê</span>';
          return;
        }
        barEl.innerHTML = st.by_major.map(function (item, idx) {
          var pct = ((item.count / st.total) * 100).toFixed(1);
          var c = DIST_COLORS[idx % DIST_COLORS.length];
          return '<div class="sm-dist-seg" style="width:' + pct + '%;background:' + c + '" title="' + esc(item.major) + ': ' + item.count + ' SV (' + pct + '%)"></div>';
        }).join('');
        legEl.innerHTML = st.by_major.map(function (item, idx) {
          var c = DIST_COLORS[idx % DIST_COLORS.length];
          var avgStr = item.avg_gpa !== null ? (' · GPA TB ' + Number(item.avg_gpa).toFixed(2)) : '';
          return '<span class="sm-dist-item"><span class="sm-dist-swatch" style="background:' + c + '"></span><strong>' +
            esc(item.major) + '</strong> (' + item.count + avgStr + ')</span>';
        }).join('');
      }
    }

    function renderTable() {
      var total = state.rows.length;
      var totalPages = Math.max(1, Math.ceil(total / state.limit));
      if (state.page > totalPages) state.page = totalPages;
      var start = (state.page - 1) * state.limit;
      var slice = state.rows.slice(start, start + state.limit);

      qid('k-shown').textContent = 'Hiển thị ' + total + ' kết quả phù hợp';
      qid('pager-info').textContent = total
        ? ('Hiển thị ' + (start + 1) + '–' + Math.min(start + state.limit, total) + ' trên tổng số ' + total + ' sinh viên')
        : 'Không có sinh viên nào khớp điều kiện';
      qid('page-num').textContent = state.page + ' / ' + totalPages;
      qid('prev').disabled = state.page <= 1;
      qid('next').disabled = state.page >= totalPages;

      // Sort header indicators
      root.querySelectorAll('th.sortable').forEach(function (th) {
        var col = th.getAttribute('data-col');
        var active = col === state.sort;
        th.classList.toggle('sorted', active);
        var arr = th.querySelector('.sm-sort-arrow');
        if (arr) arr.textContent = active ? (state.order === 'asc' ? '▲' : '▼') : '⇅';
      });

      var tbody = qid('tbody');
      if (!slice.length) {
        tbody.innerHTML =
          '<tr><td colspan="9" style="text-align:center;padding:34px;color:var(--sm-muted)">' +
          'Không có dữ liệu sinh viên. Nhấn <strong>➕ Thêm sinh viên</strong> hoặc <strong>♻️ Dữ liệu mẫu</strong> để bắt đầu.' +
          '</td></tr>';
        syncBulkBar();
        return;
      }

      tbody.innerHTML = slice.map(function (s) {
        var isOwner = s.student_id === '52300262';
        var isSel = state.selected.has(s.id);
        var avaBg = AVATAR_GRADIENTS[strHash(s.student_id || s.fullname) % AVATAR_GRADIENTS.length];
        var majorCls = 'sm-major-' + (strHash(s.major || 'khac') % 6);
        var rowCls = [isOwner ? 'sm-owner-row' : '', isSel ? 'sm-selected-row' : ''].join(' ').trim();
        var gpa = gpaMeta(s.gpa);
        var contactLine = [s.gender || 'Nam', s.email, s.phone].filter(Boolean).join(' · ');

        return (
          '<tr class="' + rowCls + '">' +
          '  <td><input type="checkbox" class="sm-row-chk" data-id="' + s.id + '" ' + (isSel ? 'checked' : '') + '></td>' +
          '  <td><span class="sm-id-num">#' + s.id + '</span></td>' +
          '  <td><code>' + esc(s.student_id) + '</code></td>' +
          '  <td>' +
          '    <div class="sm-user-cell">' +
          '      <span class="sm-avatar" style="background:' + avaBg + '">' + esc(getInitials(s.fullname)) + '</span>' +
          '      <div>' +
          '        <div class="sm-name">' + esc(s.fullname) + (isOwner ? ' <span class="sm-owner-tag">Chủ dự án</span>' : '') + '</div>' +
          '        <div class="sm-sub-line">' + esc(contactLine) + '</div>' +
          '      </div>' +
          '    </div>' +
          '  </td>' +
          '  <td style="white-space:nowrap">' + formatDateVN(s.dob) + '</td>' +
          '  <td>' +
          '    <span class="sm-pill ' + majorCls + '">' + esc(s.major || 'Chưa phân ngành') + '</span>' +
          (s.class_name ? '<div class="sm-sub-line">Lớp: ' + esc(s.class_name) + '</div>' : '') +
          '  </td>' +
          '  <td>' + gpa.html + '</td>' +
          '  <td><span class="sm-pill ' + statusClass(s.status) + '"><span class="sm-dot" style="width:6px;height:6px"></span>' + esc(s.status || 'Đang học') + '</span></td>' +
          '  <td>' +
          '    <div class="sm-row-actions">' +
          '      <button class="sm-btn sm-btn-info sm-btn-sm" data-act="view" data-id="' + s.id + '" type="button" title="Xem hồ sơ">👁 Xem</button>' +
          '      <button class="sm-btn sm-btn-warn sm-btn-sm" data-act="edit" data-id="' + s.id + '" type="button" title="Chỉnh sửa">✏️ Sửa</button>' +
          '      <button class="sm-btn sm-btn-danger sm-btn-sm" data-act="del" data-id="' + s.id + '" type="button" title="Xóa">🗑️ Xóa</button>' +
          '    </div>' +
          '  </td>' +
          '</tr>'
        );
      }).join('');

      syncBulkBar();
    }

    function syncBulkBar() {
      var bar = qid('bulk');
      bar.classList.toggle('show', state.selected.size > 0);
      qid('bulk-txt').textContent = 'Đã chọn ' + state.selected.size + ' sinh viên';
      var chks = root.querySelectorAll('.sm-row-chk');
      qid('chk-all').checked = chks.length > 0 && Array.prototype.every.call(chks, function (c) { return c.checked; });
    }

    /* ---- Open Add / Edit Form ---- */
    function openForm(student) {
      var errEl = qid('form-err');
      errEl.classList.remove('show');
      qid('f-id').value = student ? student.id : '';
      qid('form-title').textContent = student
        ? ('✏️ Chỉnh sửa sinh viên: ' + student.fullname + ' (' + student.student_id + ')')
        : '➕ Thêm Sinh Viên Mới Vào MariaDB';
      qid('f-sid').value = student ? (student.student_id || '') : '';
      qid('f-name').value = student ? (student.fullname || '') : '';
      qid('f-dob').value = student ? (student.dob || '') : '';
      qid('f-gender').value = student ? (student.gender || 'Nam') : 'Nam';
      qid('f-major').value = student ? (student.major || '') : '';
      qid('f-cls').value = student ? (student.class_name || '') : '';
      qid('f-gpa').value = (student && student.gpa !== null && student.gpa !== undefined) ? student.gpa : '';
      qid('f-status').value = student ? (student.status || 'Đang học') : 'Đang học';
      qid('f-email').value = student ? (student.email || '') : '';
      qid('f-phone').value = student ? (student.phone || '') : '';
      qid('f-notes').value = student ? (student.notes || '') : '';
      openModal('form-modal');
      setTimeout(function () { qid('f-sid').focus(); }, 60);
    }

    /* ---- Open View Detail Modal ---- */
    var viewingStudent = null;
    function openView(s) {
      viewingStudent = s;
      var avaBg = AVATAR_GRADIENTS[strHash(s.student_id || s.fullname) % AVATAR_GRADIENTS.length];
      var gpa = gpaMeta(s.gpa);
      qid('view-body').innerHTML =
        '<div class="sm-profile-top">' +
        '  <span class="sm-avatar" style="background:' + avaBg + '">' + esc(getInitials(s.fullname)) + '</span>' +
        '  <div>' +
        '    <div class="sm-name" style="font-size:1.15rem">' + esc(s.fullname) + (s.student_id === '52300262' ? ' <span class="sm-owner-tag">Chủ dự án</span>' : '') + '</div>' +
        '    <div style="margin-top:5px;display:flex;gap:8px;flex-wrap:wrap;align-items:center">' +
        '      <code>' + esc(s.student_id) + '</code>' +
        '      <span class="sm-pill ' + statusClass(s.status) + '"><span class="sm-dot" style="width:6px;height:6px"></span>' + esc(s.status || 'Đang học') + '</span>' +
        '    </div>' +
        '  </div>' +
        '</div>' +
        '<div class="sm-detail-grid">' +
        '  <div class="sm-detail-item"><div class="sm-detail-k">ID bản ghi (DB)</div><div class="sm-detail-v">#' + s.id + '</div></div>' +
        '  <div class="sm-detail-item"><div class="sm-detail-k">Ngày sinh / Giới tính</div><div class="sm-detail-v">' + formatDateVN(s.dob) + ' · ' + esc(s.gender || 'Nam') + '</div></div>' +
        '  <div class="sm-detail-item"><div class="sm-detail-k">Chuyên ngành</div><div class="sm-detail-v">' + esc(s.major || '—') + '</div></div>' +
        '  <div class="sm-detail-item"><div class="sm-detail-k">Lớp hành chính</div><div class="sm-detail-v">' + esc(s.class_name || '—') + '</div></div>' +
        '  <div class="sm-detail-item"><div class="sm-detail-k">Điểm GPA &amp; Xếp loại</div><div class="sm-detail-v" style="color:' + gpa.color + '">' + (s.gpa !== null && s.gpa !== undefined ? (Number(s.gpa).toFixed(2) + ' / 4.00 (' + gpa.rank + ')') : 'Chưa cập nhật') + '</div></div>' +
        '  <div class="sm-detail-item"><div class="sm-detail-k">Số điện thoại</div><div class="sm-detail-v">' + esc(s.phone || '—') + '</div></div>' +
        '  <div class="sm-detail-item full"><div class="sm-detail-k">Email</div><div class="sm-detail-v">' + esc(s.email || '—') + '</div></div>' +
        '  <div class="sm-detail-item full"><div class="sm-detail-k">Ghi chú</div><div class="sm-detail-v">' + esc(s.notes || 'Không có ghi chú') + '</div></div>' +
        '</div>';
      openModal('view-modal');
    }

    qid('view-edit').addEventListener('click', function () {
      if (!viewingStudent) return;
      closeModal('view-modal');
      openForm(viewingStudent);
    });
    qid('view-del').addEventListener('click', function () {
      if (!viewingStudent) return;
      closeModal('view-modal');
      confirmDeleteSingle(viewingStudent);
    });

    function confirmDeleteSingle(s) {
      state.deleteTarget = { type: 'single', id: s.id };
      qid('del-msg').innerHTML =
        'Bạn có chắc muốn xóa sinh viên <strong>' + esc(s.fullname) + '</strong> (MSSV: <code>' + esc(s.student_id) + '</code>) khỏi CSDL MariaDB? Thao tác này không thể hoàn tác.';
      openModal('del-modal');
    }

    /* ---- Event Bindings ---- */
    qid('add').addEventListener('click', function () { openForm(null); });

    qid('form').addEventListener('submit', async function (e) {
      e.preventDefault();
      var id = qid('f-id').value;
      var payload = {
        student_id: qid('f-sid').value.trim(),
        fullname: qid('f-name').value.trim(),
        dob: qid('f-dob').value || null,
        gender: qid('f-gender').value,
        major: qid('f-major').value.trim(),
        class_name: qid('f-cls').value.trim(),
        gpa: qid('f-gpa').value === '' ? null : Number(qid('f-gpa').value),
        status: qid('f-status').value,
        email: qid('f-email').value.trim(),
        phone: qid('f-phone').value.trim(),
        notes: qid('f-notes').value.trim()
      };
      var errEl = qid('form-err');
      var saveBtn = qid('save-btn');
      errEl.classList.remove('show');
      saveBtn.disabled = true;
      try {
        var res = await fetch(id ? (apiBase + '/' + id) : apiBase, {
          method: id ? 'PUT' : 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        var data = await res.json();
        if (!res.ok) throw new Error(data.error || 'Không thể lưu dữ liệu');
        closeModal('form-modal');
        showToast(id ? 'Đã cập nhật sinh viên thành công!' : 'Đã thêm sinh viên mới vào MariaDB!', 'ok');
        await loadData(true);
      } catch (err) {
        errEl.textContent = err.message;
        errEl.classList.add('show');
      } finally {
        saveBtn.disabled = false;
      }
    });

    qid('tbody').addEventListener('click', function (e) {
      var btn = e.target.closest('button[data-act]');
      if (!btn) return;
      var act = btn.getAttribute('data-act');
      var id = Number(btn.getAttribute('data-id'));
      var s = state.rows.find(function (x) { return x.id === id; });
      if (!s) return;
      if (act === 'view') openView(s);
      else if (act === 'edit') openForm(s);
      else if (act === 'del') confirmDeleteSingle(s);
    });

    qid('tbody').addEventListener('change', function (e) {
      if (!e.target.classList.contains('sm-row-chk')) return;
      var id = Number(e.target.getAttribute('data-id'));
      if (e.target.checked) state.selected.add(id);
      else state.selected.delete(id);
      renderTable();
    });

    qid('chk-all').addEventListener('change', function (e) {
      root.querySelectorAll('.sm-row-chk').forEach(function (c) {
        var id = Number(c.getAttribute('data-id'));
        if (e.target.checked) state.selected.add(id);
        else state.selected.delete(id);
      });
      renderTable();
    });

    qid('bulk-clear').addEventListener('click', function () {
      state.selected.clear();
      renderTable();
    });

    qid('bulk-del').addEventListener('click', function () {
      if (!state.selected.size) return;
      state.deleteTarget = { type: 'bulk', ids: Array.from(state.selected) };
      qid('del-msg').textContent = 'Bạn có chắc muốn xóa vĩnh viễn ' + state.selected.size + ' sinh viên đã chọn khỏi MariaDB?';
      openModal('del-modal');
    });

    qid('del-ok').addEventListener('click', async function () {
      if (!state.deleteTarget) return;
      var btn = qid('del-ok');
      btn.disabled = true;
      try {
        if (state.deleteTarget.type === 'single') {
          var r = await fetch(apiBase + '/' + state.deleteTarget.id, { method: 'DELETE' });
          var d = await r.json();
          if (!r.ok) throw new Error(d.error || 'Lỗi xóa bản ghi');
          state.selected.delete(state.deleteTarget.id);
          showToast('Đã xóa sinh viên khỏi MariaDB', 'ok');
        } else {
          var r2 = await fetch(apiBase + '/bulk-delete', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ ids: state.deleteTarget.ids })
          });
          var d2 = await r2.json();
          if (!r2.ok) throw new Error(d2.error || 'Lỗi xóa hàng loạt');
          state.selected.clear();
          showToast(d2.message || 'Đã xóa các sinh viên đã chọn', 'ok');
        }
        closeModal('del-modal');
        await loadData(true);
      } catch (err) {
        showToast(err.message, 'err');
      } finally {
        btn.disabled = false;
      }
    });

    /* ---- Import JSON Modal ---- */
    qid('import').addEventListener('click', function () {
      qid('imp-err').classList.remove('show');
      if (!qid('imp-text').value.trim()) {
        qid('imp-text').value = JSON.stringify([
          {
            student_id: 'SV010',
            fullname: 'Võ Hoàng Nam',
            dob: '2004-04-12',
            gender: 'Nam',
            major: 'Cloud Computing',
            class_name: '24CC02',
            gpa: 3.68,
            email: 'sv010@student.cloud.local',
            phone: '0967890123',
            status: 'Đang học',
            notes: 'Nhập hàng loạt qua JSON Import'
          }
        ], null, 2);
      }
      openModal('import-modal');
    });
    qid('imp-sample').addEventListener('click', function () {
      qid('imp-text').value = JSON.stringify([
        {
          student_id: 'SV011',
          fullname: 'Đặng Thu Hà',
          dob: '2004-08-22',
          gender: 'Nữ',
          major: 'Artificial Intelligence',
          class_name: '24AI01',
          gpa: 3.85,
          email: 'sv011@student.cloud.local',
          phone: '0978901234',
          status: 'Đang học',
          notes: 'Nghiên cứu AI & Cloud'
        },
        {
          student_id: 'SV012',
          fullname: 'Bùi Quốc Bảo',
          dob: '2003-12-05',
          gender: 'Nam',
          major: 'Cybersecurity',
          class_name: '23CS02',
          gpa: 3.42,
          email: 'sv012@student.cloud.local',
          phone: '0989012345',
          status: 'Đang học',
          notes: 'Pentest & Network Security'
        }
      ], null, 2);
    });
    qid('imp-run').addEventListener('click', async function () {
      var errEl = qid('imp-err');
      errEl.classList.remove('show');
      var parsed;
      try {
        parsed = JSON.parse(qid('imp-text').value);
      } catch (e) {
        errEl.textContent = 'JSON không hợp lệ: ' + e.message;
        errEl.classList.add('show');
        return;
      }
      try {
        var r = await fetch(apiBase + '/import', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(parsed)
        });
        var d = await r.json();
        if (!r.ok) throw new Error(d.error || 'Lỗi nhập dữ liệu');
        closeModal('import-modal');
        showToast(d.message || 'Nhập dữ liệu thành công!', 'ok');
        await loadData(true);
      } catch (err) {
        errEl.textContent = err.message;
        errEl.classList.add('show');
      }
    });

    /* ---- Filters, Sort, Pagination, Utilities ---- */
    root.querySelectorAll('th.sortable').forEach(function (th) {
      th.addEventListener('click', function () {
        var col = th.getAttribute('data-col');
        if (state.sort === col) state.order = state.order === 'asc' ? 'desc' : 'asc';
        else { state.sort = col; state.order = 'asc'; }
        loadData(true);
      });
    });

    var searchTimer;
    qid('q').addEventListener('input', function () {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(function () {
        state.page = 1;
        loadData(true);
      }, 220);
    });
    ['major', 'status', 'gender'].forEach(function (f) {
      qid(f).addEventListener('change', function () {
        state.page = 1;
        loadData(true);
      });
    });
    qid('clear').addEventListener('click', function () {
      qid('q').value = '';
      qid('major').value = '';
      qid('status').value = '';
      qid('gender').value = '';
      state.page = 1;
      loadData(true);
    });

    qid('limit').addEventListener('change', function (e) {
      state.limit = Number(e.target.value);
      state.page = 1;
      renderTable();
    });
    qid('prev').addEventListener('click', function () {
      if (state.page > 1) { state.page--; renderTable(); }
    });
    qid('next').addEventListener('click', function () {
      state.page++;
      renderTable();
    });

    qid('csv').addEventListener('click', function () {
      var p = buildQueryParams();
      p.set('type', 'csv');
      window.location.href = apiBase + '/export?' + p.toString();
      showToast('Đang tải file CSV (UTF-8 chuẩn Excel)...', 'info');
    });

    qid('reset').addEventListener('click', async function () {
      try {
        var r = await fetch(apiBase + '/reset-demo', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: '{}'
        });
        var d = await r.json();
        showToast(d.message || 'Đã khôi phục dữ liệu mẫu', r.ok ? 'ok' : 'err');
        await loadData(true);
      } catch (err) {
        showToast('Lỗi khôi phục mẫu: ' + err.message, 'err');
      }
    });

    qid('refresh').addEventListener('click', function () {
      loadData(false).then(function () {
        showToast('Đã đồng bộ dữ liệu mới nhất từ MariaDB', 'info');
      });
    });

    loadData(true);
  }

  global.initStudentManager = initStudentManager;
  global.resolveStudentApiBase = resolveApiBase;
})(window);
