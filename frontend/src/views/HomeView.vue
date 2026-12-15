<script setup>
import WelcomeTour from '../components/WelcomeTour.vue'
</script>
<template>
  <main class="mx-auto flex max-w-3xl flex-col items-center gap-16 px-6 py-16 text-center">

    <WelcomeTour />

    <section class="flex flex-col items-center gap-6">
      <h1 class="text-5xl font-light sm:text-7xl">Software Engineering Project Group 3</h1>
      <p class="max-w-2xl text-base leading-relaxed sm:text-lg">
        Welcome to our project website! The objective is to create a pattern recognition model for the
        Linear A language.
      </p>

      <RouterLink
        to="/tablet-demo"
        class="rounded bg-bar px-8 py-2 font-medium shadow-sm hover:brightness-95 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">
        Check out the Demo
      </RouterLink>
    </section>

    <section class="flex flex-col items-center gap-3">
      <h2 class="text-xl font-bold">Information</h2>
      <p class="max-w-2xl leading-relaxed">
        The tutorial is out now! Check it out
        <u>
        <RouterLink to="/tutorials">here</RouterLink>.
        </u>
      </p>
    </section>

    <section class="flex flex-col items-center gap-3">
      <h2 class="text-xl font-bold">About the project</h2>
      <p class="max-w-2xl leading-relaxed">
        The project is based on the Linear A language (see <a>lineara.eu</a>), a language from the island of Crete that hasn't been deciphered yet.
        We trained a pattern recognition model that can recognize Linear A tablets and characters. The model generates bounding boxes around the characters of a tablet.
        It gives a confidence score and a possible pronunciation. Our project includes multiple features such as tablet analysis, community forum or tablet edition.
      </p>
    </section>

  </main>
</template>
