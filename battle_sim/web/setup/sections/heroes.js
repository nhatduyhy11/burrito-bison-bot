// Hero section: the 5-slot lineup (+ summoned Joker), or the Đêm Đỏ teams. Per-slot cards: heroes/card.js.
import { html, Accordion } from "../ui/index.js";
import { isBlood } from "../profile/state.js";
import { hasSummonedJoker, JOKER_SUMMON } from "../../rules/hero-lineup.js";
import { BloodTeams } from "./blood-teams.js";
import { HeroCard } from "./heroes/card.js";

export function HeroesSection({ ctx }) {
  const blood = isBlood(ctx.state);
  const hint = blood ? "Đêm Đỏ · 3 hero Master + 3 hero Guest · Joker ở slot 4 bên có Loli"
    : "5 slot bắt buộc · Joker hỗ trợ chỉ hiện khi skin Loli kích hoạt";
  return html`
    <${Accordion} title="Hero" hint=${hint}>
      ${blood ? html`<${BloodTeams} ctx=${ctx} />` : html`<${HeroesBody} ctx=${ctx} />`}
    <//>
  `;
}

function HeroesBody({ ctx }) {
  const { state } = ctx;
  const cards = state.heroes.map(
    (hero, index) => html`<${HeroCard} key=${index} ctx=${ctx} hero=${hero} index=${index} />`,
  );
  const loli = state.heroes.find(({ name }) => name === JOKER_SUMMON.hero);
  const showJoker = hasSummonedJoker(state.heroes, loli?.custom && loli.slots.includes(JOKER_SUMMON.skin));
  return html`
    ${cards}
    ${showJoker && html`<${HeroCard} ctx=${ctx} hero=${state.summonedJoker} index=${5} summoned=${true} />`}
    <div class="note">
      Ưu tiên dữ liệu hero trong trận, rồi roster của acc nếu capture có lưu. Hero ngoài cả hai nguồn mượn chỉ số trung bình, level và level skill của các
      hero cùng độ hiếm trong capture (gần đúng, ±10%). Tắt "Tùy chỉnh" giữ toàn bộ dữ liệu hero từ capture. Bật mới sửa skin, Dị Năng, Thánh Khí, Dị Vật và Thần Khí; Dị Năng bắt đầu từ 0. Roster lobby thường có thể thiếu trang bị; roster Đêm Đỏ đầy đủ hơn.
    </div>
  `;
}
