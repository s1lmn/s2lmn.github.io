const header = document.querySelector(".site-header");
const menuToggle = document.querySelector(".menu-toggle");
const mobileMenu = document.querySelector(".mobile-menu");
const mobileLinks = document.querySelectorAll(".mobile-menu a");
const revealItems = document.querySelectorAll("[data-reveal]");
const faqItems = document.querySelectorAll(".faq-item");

const form = document.querySelector(".contact-form");
const formStatus = document.querySelector(".form-status");
const calcButton = document.querySelector(".button-calc");
const estimateCard = document.querySelector(".estimate-card");
const estimateTotal = document.querySelector(".estimate-total");
const estimateProduct = document.querySelector('[data-estimate="product"]');
const estimateService = document.querySelector('[data-estimate="service"]');
const estimateDelivery = document.querySelector('[data-estimate="delivery"]');
const orderDetailsStep = document.querySelector(".order-step-details");
const detailsFields = document.querySelector(".details-fields");
const orderTabs = document.querySelectorAll(".order-tab");
const requestTypeInput = document.querySelector("#request-type");
const stepOneTitle = document.querySelector("[data-step-one-title]");
const stepOneCopy = document.querySelector("[data-step-one-copy]");
const stepTwoCopy = document.querySelector("[data-step-two-copy]");

const currencyInputs = document.querySelectorAll('input[name="currency"]');
const storeInput = document.querySelector("#store");
const itemNameInput = document.querySelector("#item-name");
const planNameInput = document.querySelector("#plan-name");
const priceInput = document.querySelector("#product-price");
const linkInput = document.querySelector("#product-link");
const quoteTotalInput = document.querySelector("#quote-total");
const quoteCurrencyInput = document.querySelector("#quote-currency");
const deliveryAddressInput = document.querySelector("#delivery-address");
const recipientTargetInput = document.querySelector("#recipient-target");
const customerNoteInput = document.querySelector("#customer-note");
const messengerTypeInput = document.querySelector("#messenger-type");
const messengerContactInput = document.querySelector("#messenger-contact");
const receiptEmailInput = document.querySelector("#receipt-email");
const phoneInput = document.querySelector("#phone");

const storeLabel = document.querySelector("#store-label");
const itemNameLabel = document.querySelector("#item-name-label");
const planNameLabel = document.querySelector("#plan-name-label");
const productPriceLabel = document.querySelector("#product-price-label");
const productLinkLabel = document.querySelector("#product-link-label");
const deliveryAddressLabel = document.querySelector("#delivery-address-label");
const recipientTargetLabel = document.querySelector("#recipient-target-label");
const customerNoteLabel = document.querySelector("#customer-note-label");

const planNameRow = document.querySelector("#plan-name-row");
const deliveryAddressRow = document.querySelector("#delivery-address-row");
const recipientTargetRow = document.querySelector("#recipient-target-row");

const syncHeaderState = () => {
  header?.classList.toggle("is-scrolled", window.scrollY > 8);
};

syncHeaderState();
window.addEventListener("scroll", syncHeaderState, { passive: true });

if (menuToggle && mobileMenu) {
  menuToggle.addEventListener("click", () => {
    const isOpen = mobileMenu.classList.toggle("is-open");
    menuToggle.setAttribute("aria-expanded", String(isOpen));
  });

  mobileLinks.forEach((link) => {
    link.addEventListener("click", () => {
      mobileMenu.classList.remove("is-open");
      menuToggle.setAttribute("aria-expanded", "false");
    });
  });
}

const revealObserver = new IntersectionObserver(
  (entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add("is-visible");
        revealObserver.unobserve(entry.target);
      }
    });
  },
  { threshold: 0.18 },
);

revealItems.forEach((item) => revealObserver.observe(item));

faqItems.forEach((item) => {
  const trigger = item.querySelector(".faq-trigger");
  if (!trigger) {
    return;
  }

  trigger.addEventListener("click", () => {
    const isOpen = item.classList.toggle("is-open");
    trigger.setAttribute("aria-expanded", String(isOpen));
  });
});

const quoteConfig = {
  cny: { label: "CNY", rate: 11 },
  usd: { label: "USD", rate: 78 },
  eur: { label: "EUR", rate: 88 },
};

const scenarioConfig = {
  physical: {
    stepOneTitle: "Рассчитайте стоимость заказа",
    stepOneCopy:
      "Укажите магазин, товар, валюту, ссылку и цену. После расчета откроется оформление заявки.",
    stepTwoCopy:
      "После расчета укажите адрес доставки и контакты, чтобы мы подготовили заявку и вернулись с подтверждением.",
    storeLabel: "Магазин / площадка",
    storePlaceholder: "Например: Farfetch, Poizon, Amazon",
    itemLabel: "Что нужно купить",
    itemPlaceholder: "Например: New Balance 1906R",
    planLabel: "Тариф / период",
    planPlaceholder: "",
    priceLabel: "Цена товара",
    pricePlaceholder: "Например: 399",
    linkLabel: "Ссылка на товар",
    linkPlaceholder: "https://...",
    deliveryLabel: "Адрес доставки",
    deliveryPlaceholder: "Город, улица, дом, квартира, индекс",
    targetLabel: "Аккаунт или email для активации",
    targetPlaceholder: "",
    noteLabel: "Комментарий к заказу",
    notePlaceholder: "Размер, цвет, нужна ли проверка товара, дедлайн или другие пожелания",
    submitReadyCopy:
      "Расчет готов. Теперь укажите адрес доставки и контакты, чтобы отправить заявку.",
    manualReadyCopy:
      "Для валюты «Другое» автоматический расчет не нужен. Заполните адрес и контакты для отправки заявки.",
    invalidatedCopy:
      "Параметры заказа изменились. Обновите следующий шаг перед отправкой заявки.",
    calcLabel: "Получить расчет",
    manualLabel: "Перейти к заявке без расчета",
    showPlan: false,
    showDelivery: true,
    showTarget: false,
    linkRequired: true,
    targetRequired: false,
    requiresQuote: true,
  },
  subscription: {
    stepOneTitle: "Подготовьте заявку на подписку",
    stepOneCopy:
      "Укажите сервис, тариф, цену и аккаунт для продления или нового оформления. Доставка и логистика здесь не нужны.",
    stepTwoCopy:
      "Проверьте аккаунт для активации и оставьте контакты, чтобы мы подтвердили детали подписки.",
    storeLabel: "Сервис",
    storePlaceholder: "Например: Spotify, YouTube Premium, ChatGPT Plus",
    itemLabel: "Что нужно оформить",
    itemPlaceholder: "Например: продление доступа или новый аккаунт",
    planLabel: "Тариф / период",
    planPlaceholder: "Например: Family на 12 месяцев",
    priceLabel: "Цена подписки",
    pricePlaceholder: "Например: 19.99",
    linkLabel: "Ссылка на сервис или тариф",
    linkPlaceholder: "https://... (если есть)",
    deliveryLabel: "Адрес доставки",
    deliveryPlaceholder: "",
    targetLabel: "Аккаунт или email для активации",
    targetPlaceholder: "Email, логин или описание аккаунта для продления",
    noteLabel: "Комментарий по подписке",
    notePlaceholder: "Регион, нужен ли новый аккаунт, семейный или индивидуальный план и другие детали",
    submitReadyCopy:
      "Данные по подписке собраны. Проверьте аккаунт для активации и отправьте заявку.",
    manualReadyCopy:
      "Форма подписки готова. Заполните аккаунт для активации и контакты, затем отправьте заявку.",
    invalidatedCopy:
      "Данные подписки изменились. Сначала снова подтвердите сценарий, затем отправьте заявку.",
    calcLabel: "Перейти к оформлению подписки",
    manualLabel: "Перейти к оформлению подписки",
    showPlan: true,
    showDelivery: false,
    showTarget: true,
    linkRequired: false,
    targetRequired: true,
    requiresQuote: false,
  },
  digital: {
    stepOneTitle: "Подготовьте заявку на цифровой товар",
    stepOneCopy:
      "Укажите площадку, что именно нужно купить, цену и куда передать доступ. Это подходит для ключей, кодов, gift card и другого цифрового контента.",
    stepTwoCopy:
      "Оставьте контакты и данные для передачи доступа. Мы вернемся с подтверждением и следующими шагами.",
    storeLabel: "Площадка / сервис",
    storePlaceholder: "Например: Steam, PlayStation Store, Adobe, gift card store",
    itemLabel: "Что нужно купить",
    itemPlaceholder: "Например: ключ игры, gift card, лицензия или код пополнения",
    planLabel: "Формат / версия",
    planPlaceholder: "",
    priceLabel: "Стоимость цифрового товара",
    pricePlaceholder: "Например: 49.99",
    linkLabel: "Ссылка на товар или описание",
    linkPlaceholder: "https://... (если есть)",
    deliveryLabel: "Адрес доставки",
    deliveryPlaceholder: "",
    targetLabel: "Куда передать доступ",
    targetPlaceholder: "Email, логин, ID аккаунта или другой удобный способ передачи",
    noteLabel: "Комментарий по цифровому товару",
    notePlaceholder: "Номинал, регион, платформа, язык, версия или другие важные детали",
    submitReadyCopy:
      "Данные по цифровому товару собраны. Теперь проверьте контакты и отправьте заявку.",
    manualReadyCopy:
      "Форма цифрового товара готова. Укажите, куда передать доступ, и отправьте заявку.",
    invalidatedCopy:
      "Параметры цифрового товара изменились. Сначала снова подтвердите сценарий, затем отправьте заявку.",
    calcLabel: "Перейти к оформлению цифрового товара",
    manualLabel: "Перейти к оформлению цифрового товара",
    showPlan: false,
    showDelivery: false,
    showTarget: true,
    linkRequired: false,
    targetRequired: true,
    requiresQuote: false,
  },
};

let hasQuote = false;
let quoteIsDirty = false;

const rubFormatter = new Intl.NumberFormat("ru-RU", {
  style: "currency",
  currency: "RUB",
  maximumFractionDigits: 0,
});

const formatRub = (value) => rubFormatter.format(Math.round(value));

const getSelectedRequestType = () => requestTypeInput?.value || "physical";

const getSelectedCurrency = () => {
  const checkedInput = Array.from(currencyInputs).find((input) => input.checked);
  return checkedInput ? checkedInput.value : "cny";
};

const getCurrencyLabel = () => {
  const currency = getSelectedCurrency();
  return currency === "other" ? "OTHER" : quoteConfig[currency]?.label || "OTHER";
};

const getScenario = () => scenarioConfig[getSelectedRequestType()] || scenarioConfig.physical;

const clearEstimate = () => {
  if (estimateCard) {
    estimateCard.hidden = true;
  }
};

const lockDetails = () => {
  orderDetailsStep?.classList.add("is-locked");
  if (detailsFields) {
    detailsFields.hidden = true;
  }
};

const unlockDetails = () => {
  orderDetailsStep?.classList.remove("is-locked");
  if (detailsFields) {
    detailsFields.hidden = false;
  }
};

const updateActionButton = () => {
  const scenario = getScenario();
  if (!calcButton) {
    return;
  }

  if (!scenario.requiresQuote) {
    calcButton.textContent = scenario.calcLabel;
    return;
  }

  calcButton.textContent =
    getSelectedCurrency() === "other" ? scenario.manualLabel : scenario.calcLabel;
};

const updateScenarioUI = () => {
  const requestType = getSelectedRequestType();
  const scenario = getScenario();

  orderTabs.forEach((tab) => {
    const isActive = tab.dataset.requestType === requestType;
    tab.classList.toggle("is-active", isActive);
    tab.setAttribute("aria-selected", String(isActive));
  });

  if (stepOneTitle) {
    stepOneTitle.textContent = scenario.stepOneTitle;
  }
  if (stepOneCopy) {
    stepOneCopy.textContent = scenario.stepOneCopy;
  }
  if (stepTwoCopy) {
    stepTwoCopy.textContent = scenario.stepTwoCopy;
  }

  if (storeLabel) {
    storeLabel.textContent = scenario.storeLabel;
  }
  if (storeInput) {
    storeInput.placeholder = scenario.storePlaceholder;
  }

  if (itemNameLabel) {
    itemNameLabel.textContent = scenario.itemLabel;
  }
  if (itemNameInput) {
    itemNameInput.placeholder = scenario.itemPlaceholder;
  }

  if (planNameLabel) {
    planNameLabel.textContent = scenario.planLabel;
  }
  if (planNameInput) {
    planNameInput.placeholder = scenario.planPlaceholder;
    planNameInput.required = scenario.showPlan;
    if (!scenario.showPlan) {
      planNameInput.value = "";
    }
  }
  if (planNameRow) {
    planNameRow.hidden = !scenario.showPlan;
  }

  if (productPriceLabel) {
    productPriceLabel.textContent = scenario.priceLabel;
  }
  if (priceInput) {
    priceInput.placeholder = scenario.pricePlaceholder;
  }

  if (productLinkLabel) {
    productLinkLabel.textContent = scenario.linkLabel;
  }
  if (linkInput) {
    linkInput.placeholder = scenario.linkPlaceholder;
    linkInput.required = scenario.linkRequired;
  }

  if (deliveryAddressLabel) {
    deliveryAddressLabel.textContent = scenario.deliveryLabel;
  }
  if (deliveryAddressInput) {
    deliveryAddressInput.placeholder = scenario.deliveryPlaceholder;
    if (!scenario.showDelivery) {
      deliveryAddressInput.value = "";
    }
  }
  if (deliveryAddressRow) {
    deliveryAddressRow.hidden = !scenario.showDelivery;
  }

  if (recipientTargetLabel) {
    recipientTargetLabel.textContent = scenario.targetLabel;
  }
  if (recipientTargetInput) {
    recipientTargetInput.placeholder = scenario.targetPlaceholder;
    recipientTargetInput.required = scenario.targetRequired;
    if (!scenario.showTarget) {
      recipientTargetInput.value = "";
    }
  }
  if (recipientTargetRow) {
    recipientTargetRow.hidden = !scenario.showTarget;
  }

  if (customerNoteLabel) {
    customerNoteLabel.textContent = scenario.noteLabel;
  }
  if (customerNoteInput) {
    customerNoteInput.placeholder = scenario.notePlaceholder;
  }

  clearEstimate();
  lockDetails();
  hasQuote = false;
  quoteIsDirty = false;
  updateActionButton();

  if (formStatus) {
    formStatus.classList.remove("is-success");
    formStatus.textContent = "";
  }
};

const invalidateQuote = () => {
  if (!hasQuote) {
    return;
  }

  quoteIsDirty = true;
  clearEstimate();
  lockDetails();
  formStatus?.classList.remove("is-success");
  if (formStatus) {
    formStatus.textContent = getScenario().invalidatedCopy;
  }
};

const collectBaseData = () => ({
  requestType: getSelectedRequestType(),
  store: storeInput?.value.trim() || "",
  itemName: itemNameInput?.value.trim() || "",
  planName: planNameInput?.value.trim() || "",
  productLink: linkInput?.value.trim() || "",
  productPrice: priceInput?.value || "",
});

const validateStepOne = () => {
  const scenario = getScenario();
  const data = collectBaseData();
  const rawPrice = Number(data.productPrice);

  if (!data.store || !data.itemName || !rawPrice || rawPrice <= 0) {
    return { error: "Заполните площадку, описание заказа и цену, чтобы продолжить." };
  }

  if (scenario.linkRequired && !data.productLink) {
    return { error: "Добавьте ссылку на товар, чтобы мы могли корректно проверить заявку." };
  }

  if (scenario.showPlan && !data.planName) {
    return { error: "Укажите тариф или период подписки, чтобы продолжить." };
  }

  return {
    ...data,
    rawPrice,
    currency: getSelectedCurrency(),
    currencyLabel: getCurrencyLabel(),
  };
};

const unlockManualOrder = (message) => {
  clearEstimate();
  if (quoteTotalInput) {
    quoteTotalInput.value = "manual";
  }
  if (quoteCurrencyInput) {
    quoteCurrencyInput.value = getCurrencyLabel();
  }

  unlockDetails();

  hasQuote = true;
  quoteIsDirty = false;
  if (formStatus) {
    formStatus.classList.remove("is-success");
    formStatus.textContent = message;
  }
};

const renderPhysicalQuote = (quote) => {
  const productTotal = quote.rawPrice * quote.rate;
  const serviceTotal = Math.max(productTotal * 0.08, 690);
  const deliveryTotal = productTotal < 15000 ? 1290 : 1790;
  const total = productTotal + serviceTotal + deliveryTotal;

  if (estimateCard) {
    estimateCard.hidden = false;
  }
  if (estimateTotal) {
    estimateTotal.textContent = formatRub(total);
  }
  if (estimateProduct) {
    estimateProduct.textContent = formatRub(productTotal);
  }
  if (estimateService) {
    estimateService.textContent = formatRub(serviceTotal);
  }
  if (estimateDelivery) {
    estimateDelivery.textContent = formatRub(deliveryTotal);
  }

  if (quoteTotalInput) {
    quoteTotalInput.value = String(Math.round(total));
  }
  if (quoteCurrencyInput) {
    quoteCurrencyInput.value = quote.currencyLabel;
  }

  unlockDetails();

  hasQuote = true;
  quoteIsDirty = false;
  if (formStatus) {
    formStatus.classList.remove("is-success");
    formStatus.textContent = getScenario().submitReadyCopy;
  }
};

const getPhysicalQuote = () => {
  const base = validateStepOne();
  if (base.error) {
    return base;
  }

  if (base.currency === "other") {
    return { manualOrder: true };
  }

  return {
    ...base,
    rate: quoteConfig[base.currency].rate,
  };
};

orderTabs.forEach((tab) => {
  tab.addEventListener("click", () => {
    if (!requestTypeInput || requestTypeInput.value === tab.dataset.requestType) {
      return;
    }

    requestTypeInput.value = tab.dataset.requestType || "physical";
    updateScenarioUI();
  });
});

currencyInputs.forEach((input) => {
  input.addEventListener("change", () => {
    updateActionButton();
    invalidateQuote();
  });
});

[
  storeInput,
  itemNameInput,
  planNameInput,
  priceInput,
  linkInput,
].forEach((input) => {
  if (!input) {
    return;
  }

  input.addEventListener("input", invalidateQuote);
  input.addEventListener("change", invalidateQuote);
});

updateScenarioUI();

if (calcButton && formStatus) {
  calcButton.addEventListener("click", () => {
    const scenario = getScenario();
    formStatus.classList.remove("is-success");

    if (scenario.requiresQuote) {
      const quote = getPhysicalQuote();
      if (quote.error) {
        formStatus.textContent = quote.error;
        return;
      }

      if (quote.manualOrder) {
        unlockManualOrder(scenario.manualReadyCopy);
        return;
      }

      renderPhysicalQuote(quote);
      return;
    }

    const base = validateStepOne();
    if (base.error) {
      formStatus.textContent = base.error;
      return;
    }

    unlockManualOrder(scenario.manualReadyCopy);
  });
}

if (form && formStatus) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const scenario = getScenario();

    if (!hasQuote) {
      formStatus.classList.remove("is-success");
      formStatus.textContent =
        "Сначала подтвердите сценарий на первом шаге, а затем отправьте заявку.";
      return;
    }

    if (quoteIsDirty) {
      formStatus.classList.remove("is-success");
      formStatus.textContent = scenario.invalidatedCopy;
      return;
    }

    if (!phoneInput?.value.trim() || !messengerContactInput?.value.trim() || !receiptEmailInput?.value.trim()) {
      formStatus.classList.remove("is-success");
      formStatus.textContent =
        "Укажите телефон, контакт в мессенджере и email для чеков, чтобы отправить заявку.";
      return;
    }

    if (scenario.showTarget && !recipientTargetInput?.value.trim()) {
      formStatus.classList.remove("is-success");
      formStatus.textContent =
        "Для этого сценария нужен аккаунт, email или другой адрес передачи доступа.";
      return;
    }

    const payload = {
      requestType: getSelectedRequestType(),
      currency: getSelectedCurrency(),
      store: storeInput?.value.trim() || "",
      itemName: itemNameInput?.value.trim() || "",
      planName: planNameInput?.value.trim() || "",
      productPrice: priceInput?.value || "",
      productLink: linkInput?.value.trim() || "",
      quoteTotal: quoteTotalInput?.value || "",
      deliveryAddress: deliveryAddressInput?.value.trim() || "",
      recipientTarget: recipientTargetInput?.value.trim() || "",
      customerNote: customerNoteInput?.value.trim() || "",
      phone: phoneInput?.value.trim() || "",
      messengerType: messengerTypeInput?.value || "telegram",
      messengerContact: messengerContactInput?.value.trim() || "",
      receiptEmail: receiptEmailInput?.value.trim() || "",
    };

    try {
      const response = await fetch("/api/order-requests", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
      });

      const result = await response.json();

      if (!response.ok || !result.ok) {
        throw new Error(result.error || "Не удалось сохранить заявку.");
      }

      formStatus.textContent = result.message;
      formStatus.classList.add("is-success");
      form.reset();
      if (requestTypeInput) {
        requestTypeInput.value = "physical";
      }
      updateScenarioUI();
      clearEstimate();
      lockDetails();
      hasQuote = false;
      quoteIsDirty = false;
    } catch (error) {
      formStatus.classList.remove("is-success");
      formStatus.textContent =
        error instanceof Error
          ? error.message
          : "Заявка не была отправлена. Проверьте, что локальный сервер запущен.";
    }
  });
}
