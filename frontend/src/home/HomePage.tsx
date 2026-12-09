import RnaHairpinVisual from './RnaHairpinVisual';
import './home.css';

export default function HomePage() {
  return <div className="home-page">
    <header className="home-nav">
      <a className="home-brand" href="/" aria-label="Cas9Scope 首页"><span className="home-brand-mark">C</span><span><b>Cas9Scope</b><small>RNA · DNA · STRUCTURE</small></span></a>
      <nav aria-label="主导航"><a className="active" href="/">首页</a><a href="/dev/molstar">序列分析</a><a href="/structure-browser">结构浏览</a></nav>
      <a className="home-nav-cta" href="/dev/molstar">进入工作台 <span>↗</span></a>
    </header>

    <main>
      <section className="home-hero">
        <div className="home-hero-copy">
          <div className="home-kicker"><span />面向 CRISPR–Cas9 研究的序列与结构工作台</div>
          <h1>让核酸序列<br /><em>在结构中找到位置。</em></h1>
          <p>从可追溯的序列来源与逐位比对出发，连接真实结构残基和三维空间。让每一处映射都有依据，每一个未确定位置都清楚可见。</p>
          <div className="home-actions"><a className="home-primary" href="/dev/molstar">开始序列分析 <span>→</span></a><a className="home-secondary" href="/structure-browser">浏览三维结构</a></div>
          <div className="home-evidence-note"><span>01</span><div><b>证据有边界</b><small>实验来源、PDB 登记序列与用户输入分别记录。</small></div></div>
        </div>
        <div className="home-hero-art"><RnaHairpinVisual /></div>
      </section>

      <section className="home-capabilities" aria-label="平台能力">
        <div className="capability-intro"><span className="home-section-index">CAS9SCOPE · WORKFLOW</span><h2>从序列到结构，<br />沿着证据前进。</h2></div>
        <article><span className="capability-number">01</span><b>核酸序列分析</b><p>识别互补关系、错配与候选 gap，保留方向、来源和逐位坐标。</p></article>
        <article><span className="capability-number">02</span><b>参考结构映射</b><p>将输入位置关联到真实 PDB 物理残基，区分映射状态与坐标可用性。</p></article>
        <article><span className="capability-number">03</span><b>三维交互审阅</b><p>在 Mol* 中浏览本地结构，并从序列位置定位到可观测残基。</p></article>
      </section>
      <footer className="home-footer"><span>Cas9Scope</span><span>科研分析原型 · 计算结果不替代实验验证</span><a href="/structure-browser">查看结构 Demo →</a></footer>
    </main>
  </div>;
}
