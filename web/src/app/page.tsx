import Navbar from "@/components/Navbar";
import Hero from "@/components/Hero";
import Question from "@/components/Question";
import DataSection from "@/components/DataSection";
import Method from "@/components/Method";
import Results from "@/components/Results";
import GradeEffects from "@/components/GradeEffects";
import Calculator from "@/components/Calculator";
import Ranges from "@/components/Ranges";
import Limits from "@/components/Limits";
import Footer from "@/components/Footer";

export default function Home() {
  return (
    <>
      <Navbar />
      <main id="top">
        <Hero />
        <Question />
        <DataSection />
        <Method />
        <Results />
        <GradeEffects />
        <Calculator />
        <Ranges />
        <Limits />
      </main>
      <Footer />
    </>
  );
}
