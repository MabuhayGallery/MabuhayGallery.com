/* First look: a quiet invitation to see new rings before they go on the site.
   Used by the home page (visitors from the card) and by /first/.
   Counts visits as plain totals. No cookies, nothing kept about who looked. */
const firstLook = {
  at: "https://first.mabuhaygallery.com",
  html: `<section class="fl">
    <p>Each ring is made once. Leave your email and you'll see new ones two days before they go on this site.</p>
    <form novalidate>
      <input type="email" name="email" placeholder="Your email" aria-label="Your email" autocomplete="email" inputmode="email" maxlength="254" required>
      <label class="trap" aria-hidden="true">Website <input name="website" tabindex="-1" autocomplete="off"></label>
      <button>Show me first</button>
    </form>
    <p class="note" aria-live="polite">Only when there's something new. Leave any time.</p>
  </section>`,
  seen: false,
  start(from){
    const box = document.querySelector(".fl"), form = box.querySelector("form"), note = box.querySelector(".note");
    const post = (path, data) => fetch(this.at + path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ from, ...data }) });
    if (!this.seen){ this.seen = true; post("/seen").catch(() => {}); }
    form.addEventListener("submit", async e => {
      e.preventDefault();
      const field = form.elements.email, button = form.querySelector("button");
      if (!field.value.trim() || !field.checkValidity()){ note.textContent = "Please check the email address."; field.focus(); return; }
      button.disabled = true;
      try {
        const r = await post("/join", { email: field.value, website: form.elements.website.value });
        if (!r.ok) throw 0;
        form.hidden = true;
        form.style.display = "none";
        note.textContent = "Nearly there. We've sent you an email with a link to confirm. If it isn't there, look in spam.";
      } catch {
        button.disabled = false;
        note.textContent = "That didn't go through. Please try again later, or write to contact@mabuhaygallery.com.";
      }
    });
  },
};
