import React, { useState } from "react";
import { ChevronDown } from "lucide-react";
import { FAQ_ITEMS } from "../landingConfig";

const FaqSection = () => {
  const [openId, setOpenId] = useState(FAQ_ITEMS[0].id);

  const toggleItem = (id) => {
    setOpenId((prev) => (prev === id ? null : id));
  };

  return (
    <section id="faq" className="lp-faq-section" aria-labelledby="lp-faq-heading">
      <div className="lp-container">
        <div className="lp-section-head lp-section-head--center lp-reveal">
          <span className="lp-eyebrow">QUESTIONS &amp; ANSWERS</span>
          <h2 id="lp-faq-heading" className="lp-h2">
            Frequently Asked Questions
          </h2>
          <p className="lp-lead">
            Clear answers about KANAKKU, shop setup, optional GST billing, and the 14-day Premium
            trial.
          </p>
        </div>

        <div className="lp-faq-list">
          {FAQ_ITEMS.map((item) => {
            const isOpen = openId === item.id;
            const panelId = `faq-panel-${item.id}`;
            const buttonId = `faq-btn-${item.id}`;

            return (
              <div key={item.id} className="lp-faq-item lp-reveal">
                <h3 style={{ margin: 0 }}>
                  <button
                    id={buttonId}
                    type="button"
                    className="lp-faq-trigger"
                    aria-expanded={isOpen}
                    aria-controls={panelId}
                    onClick={() => toggleItem(item.id)}
                  >
                    <span>{item.question}</span>
                    <ChevronDown
                      size={18}
                      aria-hidden="true"
                      className={`lp-faq-chevron ${isOpen ? "lp-faq-chevron--open" : ""}`}
                    />
                  </button>
                </h3>
                {isOpen && (
                  <div
                    id={panelId}
                    role="region"
                    aria-labelledby={buttonId}
                    className="lp-faq-panel"
                  >
                    {item.answer}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
};

export default FaqSection;
