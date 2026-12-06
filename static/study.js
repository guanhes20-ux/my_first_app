'use strict';
// All choices come from synthetic fixtures. This file sends no requests,
// writes no cookies/storage and never creates a server-side booking.
const money = value => new Intl.NumberFormat('ru-RU').format(value) + ' ₽';
const catalogData = document.querySelector('#study-cars');
if (catalogData) {
  const cars = JSON.parse(catalogData.textContent);
  const grid = document.querySelector('#cars');
  const dialog = document.querySelector('#study-booking-dialog');
  const period = document.querySelector('#study-period');
  const client = document.querySelector('#study-client');
  const result = document.querySelector('#study-booking-result');
  let selected;
  function calculate() {
    if (!selected) return;
    const days = Number(period.value);
    document.querySelector('#study-duration').textContent = days + ' сут. × ' + money(selected.price);
    document.querySelector('#study-total').textContent = money(days * selected.price);
    result.classList.add('hidden');
  }
  function choose(car) {
    selected = car;
    document.querySelector('#study-selected-name').textContent = car.name;
    document.querySelector('#study-deposit').textContent = 'Условный залог: ' + money(car.deposit) + '. Оплата не принимается.';
    calculate();
    dialog.showModal();
  }
  function render(filter = 'Все') {
    const shown = cars.filter(car => filter === 'Все' || car.category === filter);
    document.querySelector('#car-count').textContent = shown.length + ' авто';
    grid.replaceChildren();
    shown.forEach(car => {
      const card = document.createElement('article');
      card.className = 'car-card';
      card.innerHTML = '<div class="car-picture"><span class="car-category"></span><div class="car-photo" role="img"></div><span class="car-year"></span></div><div class="car-body"><h3></h3><div class="car-specs"><span>◉ Автомат</span><span>♧ 5 мест</span><span class="fuel"></span></div><div class="car-bottom"><div><strong></strong><small> / сутки · пример</small></div><button class="select-car" type="button">Пример расчёта ↗</button></div></div>';
      const photo = card.querySelector('.car-photo');
      if (['rio', 'solaris', 'k5', 'camry', 'seltos', 'tugella'].includes(car.id)) photo.classList.add('car-photo-' + car.id);
      photo.setAttribute('aria-label', 'Сгенерированное изображение ' + car.name);
      card.querySelector('.car-category').textContent = car.category;
      card.querySelector('.car-year').textContent = car.year;
      card.querySelector('h3').textContent = car.name;
      card.querySelector('.fuel').textContent = car.fuel + ' / 100 км';
      card.querySelector('strong').textContent = money(car.price);
      card.querySelector('button').addEventListener('click', () => choose(car));
      grid.append(card);
    });
  }
  document.querySelectorAll('[data-filter]').forEach(button => button.addEventListener('click', () => {
    document.querySelectorAll('[data-filter]').forEach(other => {
      other.classList.toggle('active', other === button);
      other.setAttribute('aria-pressed', String(other === button));
    });
    render(button.dataset.filter);
  }));
  period.addEventListener('change', calculate);
  client.addEventListener('change', () => result.classList.add('hidden'));
  document.querySelector('#study-close-dialog').addEventListener('click', () => dialog.close());
  document.querySelector('#study-booking-form').addEventListener('submit', event => {
    event.preventDefault();
    result.textContent = 'Демонстрация готова: ' + client.selectedOptions[0].textContent + ', ' + selected.name + ', ' + period.value + ' сут., ' + money(selected.price * Number(period.value)) + '. Реальное бронирование не создано. Данные на сервер не отправлялись.';
    result.classList.remove('hidden');
  });
  render();
}
const profilesData = document.querySelector('#study-profiles');
if (profilesData) {
  const profiles = JSON.parse(profilesData.textContent);
  const select = document.querySelector('#study-profile');
  const result = document.querySelector('#application-result');
  select.addEventListener('change', () => {
    const profile = profiles.find(item => item.id === select.value);
    document.querySelector('#profile-name').textContent = profile.name;
    document.querySelector('#profile-document').textContent = profile.document;
    document.querySelector('#profile-address').textContent = profile.address;
    result.classList.add('hidden');
  });
  document.querySelector('#study-application').addEventListener('submit', event => {
    event.preventDefault();
    result.textContent = 'Учебная анкета ' + select.selectedOptions[0].textContent + ' показана. Анкета не отправлялась; записи в базе не создавались.';
    result.classList.remove('hidden');
  });
}
