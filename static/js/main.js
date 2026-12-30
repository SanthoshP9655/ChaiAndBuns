/* ==========================================================================
   CHAI & BUNS — Interactive Frontend JavaScript (Fetch / AJAX + UI Polish)
   ========================================================================== */

(function () {
  'use strict';

  function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
      const cookies = document.cookie.split(';');
      for (let i = 0; i < cookies.length; i++) {
        const cookie = cookies[i].trim();
        if (cookie.substring(0, name.length + 1) === name + '=') {
          cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
          break;
        }
      }
    }
    return cookieValue;
  }

  function showToast(message, type = 'success') {
    const container = document.getElementById('cb-toast-container');
    if (!container) return;
    const toast = document.createElement('div');
    toast.className = `cb-toast ${type}`;
    const icon = type === 'error' ? 'fa-circle-exclamation text-danger' : 'fa-circle-check text-warning';
    toast.innerHTML = `<i class="fa-solid ${icon}"></i><span>${message}</span>`;
    container.appendChild(toast);
    setTimeout(() => {
      toast.style.transition = 'opacity 0.25s ease, transform 0.25s ease';
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(8px)';
      setTimeout(() => toast.remove(), 260);
    }, 3000);
  }

  function setLoading(isLoading) {
    const loader = document.getElementById('cb-loader');
    if (loader) loader.classList.toggle('active', isLoading);
  }

  function updateCartBadges(count) {
    document.querySelectorAll('.js-cart-count').forEach((el) => {
      el.textContent = count;
      el.classList.remove('cart-bounce');
      void el.offsetWidth;
      el.classList.add('cart-bounce');
    });
    const mobileBar = document.getElementById('mobile-cart-bar');
    if (mobileBar) {
      mobileBar.classList.toggle('d-none', count <= 0);
    }
  }

  // Expose helpers globally for inline scripts
  window.CB = { getCookie, showToast, setLoading, updateCartBadges };

  // Sticky navbar shadow on scroll
  window.addEventListener('scroll', () => {
    const nav = document.querySelector('.cb-navbar');
    if (nav) nav.classList.toggle('scrolled', window.scrollY > 20);
  });

  // Copy coupon code on click
  document.addEventListener('click', (e) => {
    const couponEl = e.target.closest('.js-copy-coupon');
    if (couponEl) {
      const code = couponEl.dataset.code;
      navigator.clipboard?.writeText(code).catch(() => {});
      showToast(`Coupon code "${code}" copied! Apply it in your cart.`);
    }
  });

  // AJAX Quick Add to Cart
  document.addEventListener('click', async (e) => {
    const btn = e.target.closest('.js-add-to-cart');
    if (!btn) return;
    e.preventDefault();

    const url = btn.dataset.url;
    const productId = btn.dataset.productId;
    const originalHTML = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i>';

    try {
      const formData = new FormData();
      formData.append('product_id', productId);
      formData.append('quantity', btn.dataset.quantity || 1);
      formData.append('size', btn.dataset.size || 'regular');

      const res = await fetch(url, {
        method: 'POST',
        headers: {
          'X-CSRFToken': getCookie('csrftoken'),
          'X-Requested-With': 'XMLHttpRequest',
        },
        body: formData,
      });
      const data = await res.json();
      if (res.ok && data.ok) {
        updateCartBadges(data.cart_count);
        showToast(data.message, 'success');
        btn.innerHTML = '<i class="fa-solid fa-check"></i> Added';
        setTimeout(() => {
          btn.innerHTML = originalHTML;
          btn.disabled = false;
        }, 900);
      } else {
        showToast(data.message || 'Could not add item to cart.', 'error');
        btn.innerHTML = originalHTML;
        btn.disabled = false;
      }
    } catch (err) {
      showToast('Network error. Please try again.', 'error');
      btn.innerHTML = originalHTML;
      btn.disabled = false;
    }
  });

  // AJAX Wishlist Toggle
  document.addEventListener('click', async (e) => {
    const btn = e.target.closest('.js-toggle-wishlist');
    if (!btn) return;
    e.preventDefault();

    try {
      const res = await fetch(btn.dataset.url, {
        method: 'POST',
        headers: {
          'X-CSRFToken': getCookie('csrftoken'),
          'X-Requested-With': 'XMLHttpRequest',
        },
      });
      if (res.status === 401) {
        showToast('Please log in to save favorites.', 'error');
        setTimeout(() => { window.location.href = btn.dataset.loginUrl || '/accounts/login/'; }, 900);
        return;
      }
      const data = await res.json();
      if (data.ok) {
        btn.classList.toggle('active', data.in_wishlist);
        const icon = btn.querySelector('i');
        if (icon) {
          icon.classList.toggle('fa-solid', data.in_wishlist);
          icon.classList.toggle('fa-regular', !data.in_wishlist);
        }
        document.querySelectorAll('.js-wishlist-count').forEach((el) => {
          el.textContent = data.wishlist_count;
        });
        showToast(data.message, 'success');
      }
    } catch (err) {
      showToast('Unable to update wishlist right now.', 'error');
    }
  });

  // Quick-View Product Details Modal
  document.addEventListener('click', async (e) => {
    const trigger = e.target.closest('.js-quick-view');
    if (!trigger) return;
    e.preventDefault();

    const modalEl = document.getElementById('quickViewModal');
    const bodyEl = document.getElementById('quickViewModalBody');
    if (!modalEl || !bodyEl) return;

    bodyEl.innerHTML = '<div class="text-center py-5"><div class="spinner-border text-orange" role="status"></div></div>';
    const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
    modal.show();

    try {
      const res = await fetch(trigger.dataset.url, {
        headers: { 'X-Requested-With': 'XMLHttpRequest' },
      });
      const html = await res.text();
      bodyEl.innerHTML = html;
      initModalPriceCalculator(bodyEl);
    } catch (err) {
      bodyEl.innerHTML = '<div class="alert alert-danger m-3">Could not load product details.</div>';
    }
  });

  function initModalPriceCalculator(scope) {
    const form = scope.querySelector('.js-custom-cart-form');
    if (!form) return;

    const basePrice = parseFloat(form.dataset.basePrice || '0');
    const totalEl = form.querySelector('.js-calculated-price');
    const qtyInput = form.querySelector('.js-qty-input');

    function recalc() {
      let unit = basePrice;
      const checkedSize = form.querySelector('input[name="size"]:checked');
      if (checkedSize) unit += parseFloat(checkedSize.dataset.extra || '0');
      form.querySelectorAll('input[name="add_ons"]:checked').forEach((cb) => {
        unit += parseFloat(cb.dataset.price || '0');
      });
      const qty = Math.max(1, parseInt(qtyInput?.value || '1', 10));
      if (totalEl) totalEl.textContent = (unit * qty).toFixed(0);
    }

    form.querySelectorAll('input').forEach((inp) => inp.addEventListener('change', recalc));
    form.querySelectorAll('.js-qty-btn').forEach((b) => {
      b.addEventListener('click', () => {
        let q = parseInt(qtyInput.value || '1', 10);
        q = b.dataset.dir === 'up' ? Math.min(25, q + 1) : Math.max(1, q - 1);
        qtyInput.value = q;
        recalc();
      });
    });

    form.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const submitBtn = form.querySelector('button[type="submit"]');
      submitBtn.disabled = true;
      try {
        const res = await fetch(form.action, {
          method: 'POST',
          headers: {
            'X-CSRFToken': getCookie('csrftoken'),
            'X-Requested-With': 'XMLHttpRequest',
          },
          body: new FormData(form),
        });
        const data = await res.json();
        if (res.ok && data.ok) {
          updateCartBadges(data.cart_count);
          showToast(data.message, 'success');
          const modalEl = form.closest('.modal');
          if (modalEl) bootstrap.Modal.getInstance(modalEl)?.hide();
        } else {
          showToast(data.message || 'Could not add item.', 'error');
        }
      } catch (err) {
        showToast('Network error. Please try again.', 'error');
      } finally {
        submitBtn.disabled = false;
      }
    });

    recalc();
  }

  // Initialize custom cart form on Product Detail page too
  document.addEventListener('DOMContentLoaded', () => {
    initModalPriceCalculator(document);

    // Show loading spinner on checkout form submit
    document.querySelectorAll('.js-show-loader').forEach((f) => {
      f.addEventListener('submit', () => setLoading(true));
    });
  });
})();

