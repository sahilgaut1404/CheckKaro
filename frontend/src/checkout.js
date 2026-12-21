import { api } from "./api";

let loading;
function loadCheckout() {
  if (window.Razorpay) return Promise.resolve();
  if (loading) return loading;
  loading = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    const failure = () => {
      clearTimeout(timer);
      script.remove();
      loading = undefined;
      reject(
        new Error("Razorpay could not load. Check your connection and retry."),
      );
    };
    const timer = setTimeout(failure, 15000);
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.onerror = failure;
    script.onload = () => {
      clearTimeout(timer);
      if (window.Razorpay) resolve();
      else failure();
    };
    document.head.appendChild(script);
  });
  return loading;
}

export async function checkout(path, hold, name) {
  await loadCheckout();
  const order = await api(path + "/order", "POST");
  const timeout = Math.floor((hold.deadline - Date.now()) / 1000);
  if (timeout <= 0) throw new Error("Your hold expired.");
  if (!order.key?.startsWith("rzp_test_"))
    throw new Error("Test checkout unavailable.");
  return new Promise((resolve) => {
    const gateway = new window.Razorpay({
      key: order.key,
      order_id: order.order_id,
      amount: order.amount,
      currency: order.currency,
      name: "CheckKaro",
      description: name,
      timeout,
      theme: { color: "#d83b30" },
      handler: resolve,
      modal: { ondismiss: () => resolve(null) },
    });
    gateway.open();
  });
}
