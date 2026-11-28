<?php

/** @var \Illuminate\Database\Eloquent\Factory $factory */
$factory->define(findmymac_model::class, function (Faker\Generator $faker) {
    return [
        'status' => $faker->randomElement(['Enabled', 'Disabled']),
        'ownerdisplayname' => 'Demo User',
        'email' => 'demo.user@example.invalid',
        'personid' => '',
        'hostname' => 'demo-mac.local',
        'add_time' => $faker->dateTimeBetween('-1 year')->format('U'),
    ];
});
